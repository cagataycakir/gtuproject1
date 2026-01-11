import customtkinter as ctk
import tkinter
import os
import threading
import requests
from PIL import Image, ImageTk
import io
import json
from tkinter import messagebox
import time
import re

# Try importing DuckDuckGo Search
try:
    from ddgs import DDGS
    HAS_DDGS = True
except ImportError:
    try:
        from duckduckgo_search import DDGS
        HAS_DDGS = True
    except ImportError:
        HAS_DDGS = False

class ImageLabeler(ctk.CTkToplevel):
    def __init__(self, parent, image_data, current_bbox=None, on_save=None):
        super().__init__(parent)
        self.on_save = on_save
        self.title("Draw Bounding Box")
        self.geometry("800x600")
        
        # Load Image
        self.pil_img = Image.open(io.BytesIO(image_data))
        self.img_w, self.img_h = self.pil_img.size
        
        # Resize for display if too big
        display_w, display_h = 780, 480
        ratio = min(display_w/self.img_w, display_h/self.img_h)
        self.new_w = int(self.img_w * ratio)
        self.new_h = int(self.img_h * ratio)
        
        # Canvas
        self.canvas = tkinter.Canvas(self, width=self.new_w, height=self.new_h, cursor="cross", bg="black")
        self.canvas.pack(pady=10)
        
        # Draw image
        self.tk_photo = ImageTk.PhotoImage(self.pil_img.resize((self.new_w, self.new_h)))
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_photo)
        
        # BBox State
        self.rect_id = None
        self.start_x = None
        self.start_y = None
        
        # Draw existing bbox if any
        if current_bbox:
            xc, yc, w, h = current_bbox
            x1 = (xc - w/2) * self.new_w
            y1 = (yc - h/2) * self.new_h
            x2 = (xc + w/2) * self.new_w
            y2 = (yc + h/2) * self.new_h
            self.rect_id = self.canvas.create_rectangle(x1, y1, x2, y2, outline="#00FF00", width=2)

        # Bindings
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        
        # Buttons
        btn_frame = ctk.CTkFrame(self)
        btn_frame.pack(fill="x", pady=10, padx=10)
        
        ctk.CTkLabel(btn_frame, text="Draw box around object. Click Save.").pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="Save Label", fg_color="green", command=self.save).pack(side="right", padx=10)
        ctk.CTkButton(btn_frame, text="Clear / Cancel", fg_color="red", command=self.clear).pack(side="right", padx=10)

    def on_press(self, event):
        self.start_x = event.x
        self.start_y = event.y
        if self.rect_id:
            self.canvas.delete(self.rect_id)
            self.rect_id = None

    def on_drag(self, event):
        cur_x, cur_y = event.x, event.y
        if self.rect_id:
            self.canvas.coords(self.rect_id, self.start_x, self.start_y, cur_x, cur_y)
        else:
            self.rect_id = self.canvas.create_rectangle(self.start_x, self.start_y, cur_x, cur_y, outline="#00FF00", width=2)

    def on_release(self, event):
        pass

    def clear(self):
        if self.on_save: self.on_save(None)
        self.destroy()

    def save(self):
        if self.rect_id:
            coords = self.canvas.coords(self.rect_id)
            x1, y1, x2, y2 = coords
            # Normalize
            rx1, ry1 = min(x1, x2), min(y1, y2)
            rx2, ry2 = max(x1, x2), max(y1, y2)
            
            cx = (rx1 + (rx2-rx1)/2) / self.new_w
            cy = (ry1 + (ry2-ry1)/2) / self.new_h
            w = (rx2 - rx1) / self.new_w
            h = (ry2 - ry1) / self.new_h
            
            if self.on_save: self.on_save((cx, cy, w, h))
        self.destroy()

class ImageScraperWindow(ctk.CTkToplevel):
    def __init__(self, parent, save_callback, search_term=None, filename_prefix=None):
        super().__init__(parent)
        self.save_callback = save_callback
        self.search_term = search_term
        self.filename_prefix = filename_prefix
        self.title("Scrape & Label Images")
        self.geometry("900x700")
        
        self.downloaded_images = [] # List of dicts: {'data': bytes, 'url': str, 'selected': bool, 'widget': widget, 'bbox': tuple}
        self.is_searching = False

        self.create_ui()
        
        if self.search_term:
            self.after(200, self.start_search_thread)

    def create_ui(self):
        # --- Top Bar (Search) ---
        top_frame = ctk.CTkFrame(self)
        top_frame.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(top_frame, text="Search Term:").pack(side="left", padx=5)
        self.search_entry = ctk.CTkEntry(top_frame, width=200, placeholder_text="e.g. Golden Retriever")
        if self.search_term:
            self.search_entry.insert(0, self.search_term)
        self.search_entry.pack(side="left", padx=5)

        ctk.CTkLabel(top_frame, text="Count:").pack(side="left", padx=5)
        self.count_entry = ctk.CTkEntry(top_frame, width=60)
        self.count_entry.insert(0, "20")
        self.count_entry.pack(side="left", padx=5)

        self.search_btn = ctk.CTkButton(top_frame, text="Search Internet", command=self.start_search_thread)
        self.search_btn.pack(side="left", padx=10)

        self.status_lbl = ctk.CTkLabel(top_frame, text="Ready", text_color="gray")
        self.status_lbl.pack(side="left", padx=10)

        # --- Main Grid (Images) ---
        self.scroll_frame = ctk.CTkScrollableFrame(self, label_text="Select Images to Keep")
        self.scroll_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # --- Bottom Bar (Save) ---
        bot_frame = ctk.CTkFrame(self)
        bot_frame.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(bot_frame, text="Label / Class Name:").pack(side="left", padx=5)
        self.label_entry = ctk.CTkEntry(bot_frame, width=200, placeholder_text="Class Name")
        if self.search_term:
            self.label_entry.insert(0, self.search_term)
        self.label_entry.pack(side="left", padx=5)

        ctk.CTkLabel(bot_frame, text="Filename Prefix (ID):").pack(side="left", padx=5)
        self.filename_entry = ctk.CTkEntry(bot_frame, width=150, placeholder_text="e.g. n02099")
        if self.filename_prefix:
            self.filename_entry.insert(0, self.filename_prefix)
        elif self.search_term:
            self.filename_entry.insert(0, self.search_term)
        self.filename_entry.pack(side="left", padx=5)

        ctk.CTkButton(bot_frame, text="Save Selected to Dataset", fg_color="green", hover_color="darkgreen", command=self.save_selection).pack(side="right", padx=10)
        # Removed Select All / Deselect All as manual labeling is required

    def start_search_thread(self):
        if not HAS_DDGS:
            messagebox.showerror("Missing Library", "Please install 'ddgs' to use this feature.\nRun: pip install ddgs")
            return
        
        query = self.search_entry.get().strip()
        if not query:
            messagebox.showwarning("Input", "Please enter a search term.")
            return
        
        try:
            count = int(self.count_entry.get())
        except ValueError:
            count = 10

        # Auto-fill label if empty
        if not self.label_entry.get():
            self.label_entry.insert(0, query.replace(" ", "_"))
        if not self.filename_entry.get():
            self.filename_entry.insert(0, query.replace(" ", "_"))

        self.search_btn.configure(state="disabled")
        self.status_lbl.configure(text="Searching...")
        self.clear_grid()
        
        threading.Thread(target=self.run_search, args=(query, count), daemon=True).start()

    def run_search(self, query, max_results):
        try:
            results = []
            with DDGS() as ddgs:
                # Fetch images
                ddg_gen = ddgs.images(query, max_results=max_results)
                for r in ddg_gen:
                    results.append(r.get('image') or r.get('thumbnail'))
                    if len(results) >= max_results: break
            
            self.status_lbl.configure(text=f"Found {len(results)} URLs. Downloading...")
            
            for i, url in enumerate(results):
                if not url: continue
                try:
                    resp = requests.get(url, timeout=5)
                    if resp.status_code == 200:
                        img_data = resp.content
                        # Verify it's an image
                        Image.open(io.BytesIO(img_data)).verify()
                        
                        self.downloaded_images.append({
                            'data': img_data,
                            'url': url,
                            'selected': False, # Default false until labeled
                            'bbox': None,
                            'widget': None
                        })
                        # Update UI incrementally
                        self.after(10, self.add_image_to_grid, len(self.downloaded_images)-1)
                except Exception:
                    pass
            
            self.status_lbl.configure(text=f"Finished. Loaded {len(self.downloaded_images)} images.")
        except Exception as e:
            self.status_lbl.configure(text=f"Error: {e}")
        finally:
            self.search_btn.configure(state="normal")

    def clear_grid(self):
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        self.downloaded_images = []

    def add_image_to_grid(self, index):
        item = self.downloaded_images[index]
        
        try:
            pil_img = Image.open(io.BytesIO(item['data']))
            pil_img.thumbnail((150, 150))
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
            
            # Grid Layout Logic
            cols = 4
            r = index // cols
            c = index % cols
            
            frame = ctk.CTkFrame(self.scroll_frame, border_width=0)
            frame.grid(row=r, column=c, padx=5, pady=5)
            
            lbl = ctk.CTkLabel(frame, image=ctk_img, text="")
            lbl.pack(padx=4, pady=4)
            
            # Click to Label
            lbl.bind("<Button-1>", lambda e, idx=index: self.open_labeler(idx))
            frame.bind("<Button-1>", lambda e, idx=index: self.open_labeler(idx))
            
            item['widget'] = frame
        except Exception:
            pass

    def open_labeler(self, index):
        item = self.downloaded_images[index]
        
        def on_save_label(bbox):
            if bbox:
                item['bbox'] = bbox
                item['selected'] = True
                if item['widget']:
                    item['widget'].configure(border_width=4, border_color="#00FF00")
            else:
                item['bbox'] = None
                item['selected'] = False
                if item['widget']:
                    item['widget'].configure(border_width=0)
        
        ImageLabeler(self, item['data'], item['bbox'], on_save_label)

    def save_selection(self):
        label_name = self.label_entry.get().strip()
        file_prefix = self.filename_entry.get().strip()
        
        if not label_name:
            messagebox.showerror("Error", "Please enter a Class Name.")
            return
        if not file_prefix:
            messagebox.showerror("Error", "Please enter a Filename Prefix.")
            return
        
        # Sanitize label_name for folder creation
        safe_label_name = re.sub(r'[^\w\-_.]', '_', label_name)
        
        # Try to determine Class ID from prefix (if integer)
        try:
            class_id = int(file_prefix)
        except ValueError:
            class_id = 0

        selected = [img for img in self.downloaded_images if img['selected']]
        if not selected:
            messagebox.showwarning("Warning", "No images labeled/selected.")
            return

        # Create directory structure
        base_dir = os.path.join(os.getcwd(), "scraped_datasets", safe_label_name)
        img_dir = os.path.join(base_dir, "images")
        lbl_dir = os.path.join(base_dir, "labels")
        
        os.makedirs(img_dir, exist_ok=True)
        os.makedirs(lbl_dir, exist_ok=True)

        # Save Notes
        notes = {"categories": [{"id": class_id, "name": label_name}]}
        with open(os.path.join(base_dir, "notes.json"), "w") as f:
            json.dump(notes, f, indent=4)

        saved_count = 0
        for i, item in enumerate(selected):
            try:
                filename = f"{file_prefix}_{int(time.time())}_{i}"
                
                # Save Image
                with open(os.path.join(img_dir, f"{filename}.jpg"), "wb") as f:
                    f.write(item['data'])
                
                # Save Label (Manual BBox)
                # ClassID CenterX CenterY Width Height
                cx, cy, w, h = item['bbox']
                with open(os.path.join(lbl_dir, f"{filename}.txt"), "w") as f:
                    f.write(f"{class_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")
                
                saved_count += 1
            except Exception as e:
                print(f"Failed to save image: {e}")

        messagebox.showinfo("Success", f"Saved {saved_count} images to:\n{base_dir}")
        
        if self.save_callback:
            self.save_callback(base_dir)
        
        self.destroy()