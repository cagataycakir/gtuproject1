#!/bin/python3

import threading
import tkinter as tk
from tkinter import filedialog, ttk, messagebox, Toplevel
from PIL import Image, ImageTk
import os
import requests
import json
import io

class ToolTip(object):
    def __init__(self, widget):
        self.widget = widget
        self.tipwindow = None
        self.current_image = None

    def showtip(self, image_data, x, y):
        target_x = x + 20
        target_y = y + 20
        if self.tipwindow:
            self.tipwindow.wm_geometry(f"+{target_x}+{target_y}")
            if self.current_image != image_data:
                self.label.configure(image=image_data)
                self.label.image = image_data
                self.current_image = image_data
            return
        if not image_data: return
        self.tipwindow = tw = Toplevel(self.widget)
        tw.wm_overrideredirect(1)
        tw.wm_geometry(f"+{target_x}+{target_y}")
        tw.attributes("-topmost", True) 
        self.label = tk.Label(tw, image=image_data, justify=tk.LEFT, background="#ffffe0", relief=tk.SOLID, borderwidth=1)
        self.label.pack(ipadx=1)
        self.label.image = image_data
        self.current_image = image_data

    def hidetip(self):
        tw = self.tipwindow
        self.tipwindow = None
        self.current_image = None
        if tw: tw.destroy()

class DeriveItemPopup:
    def __init__(self, parent, item_id, item_name, api_base_url):
        self.top = Toplevel(parent)
        self.top.title("Derive Item")
        self.top.geometry("350x220") 
        self.item_id = item_id
        
        self.api_url = f"{api_base_url}/{item_id}/derive/"
        
        # Header
        tk.Label(self.top, text="Confirm Derivation", font=("Arial", 10, "bold")).pack(pady=10)
        
        # 1. Name Field
        tk.Label(self.top, text="Item Name:").pack(anchor="w", padx=20)
        self.entry_name = tk.Entry(self.top)
        self.entry_name.insert(0, item_name)
        self.entry_name.pack(fill="x", padx=20, pady=2)

        # 2. Image URL Field
        tk.Label(self.top, text="New Image URL (Optional):").pack(anchor="w", padx=20)
        self.entry_image = tk.Entry(self.top)
        self.entry_image.pack(fill="x", padx=20, pady=2)
        
        # Buttons
        btn_frame = tk.Frame(self.top)
        btn_frame.pack(pady=15)
        
        tk.Button(btn_frame, text="Confirm", command=self.on_confirm, bg="#ddffdd", width=10).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Cancel", command=self.top.destroy, width=10).pack(side=tk.LEFT, padx=5)

    def on_confirm(self):
        final_name = self.entry_name.get().strip()
        final_image = self.entry_image.get().strip()
        
        if not final_name:
            messagebox.showwarning("Warning", "Name is required.")
            return

        payload = {"name": final_name}
        if final_image:
            payload["image"] = final_image

        try:
            print(f"Sending POST to {self.api_url} | Data: {payload}")
            response = requests.post(self.api_url, json=payload, timeout=2)
            
            if response.status_code in [200, 201]:
                messagebox.showinfo("Success", f"Successfully derived '{final_name}'!")
                self.top.destroy()
            else:
                messagebox.showerror("Error", f"API Failed: {response.status_code}\n{response.text}")
        except Exception as e:
            messagebox.showerror("Connection Error", str(e))

class ImageEditor:
    def __init__(self, root):
        self.root = root
        self.root.title("Annotation Tool - Search & Derive")
        self.root.geometry("1600x900") # Increased width for new sidebar

        self.api_base = "http://localhost:8000/api/items"
        self.search_job = None   
        self.label_map = {} 
        self.label_images = {}
        self.image_cache = {}
        self.project_labels = [] 
        self.active_label_id = None 
        self.active_label_name = "None"
        self.last_used_id = None

        self.image_list = []
        self.current_img_index = 0
        self.base_dir = None
        self.original_image = None
        self.tk_image = None
        
        self.scale = 1.0; self.offset_x = 0; self.offset_y = 0
        self.all_rects = {} 
        self.rects = [] 
        self.current_rect_idx = None
        self.drag_action = None
        self.start_x = 0; self.start_y = 0
        self.HANDLE_SIZE = 8

        # --- Pagination State ---
        self.search_page = 1
        self.search_loading = False
        self.search_has_more = True
        self.current_query = ""
        
        # --- Gallery State ---
        self.gallery_thumbs = {} # To keep references
        self.gallery_labels = [] # List of widgets

        # Layout
        self.main_paned = tk.PanedWindow(root, orient=tk.HORIZONTAL, sashwidth=4, bg="#d9d9d9")
        self.main_paned.pack(fill=tk.BOTH, expand=True)
        
        # 1. Left Sidebar
        self.sidebar_paned = tk.PanedWindow(self.main_paned, orient=tk.VERTICAL, sashwidth=4, bg="#d9d9d9")
        self.main_paned.add(self.sidebar_paned, minsize=300)
        self.image_cache = {}
        self.CACHE_LIMIT = 50
        
        # 2. Center Content
        self.content = tk.Frame(self.main_paned, bg="gray")
        self.main_paned.add(self.content, minsize=600)
        
        # 3. Right Sidebar (Gallery) - NEW
        self.right_sidebar = tk.Frame(self.main_paned, bg="#f0f0f0")
        self.main_paned.add(self.right_sidebar, minsize=200)

        # --- Left Sidebar Components ---
        self.frame_search = tk.LabelFrame(self.sidebar_paned, text="1. Unified Search", bg="#f0f0f0", font=("Arial", 10, "bold"))
        self.sidebar_paned.add(self.frame_search, minsize=200)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self.on_search_change)
        tk.Entry(self.frame_search, textvariable=self.search_var).pack(fill=tk.X, padx=5, pady=5)
        
        self.tree_search = ttk.Treeview(self.frame_search, columns=("id"), show="tree", selectmode="browse")
        self.tree_search.column("#0", width=200)
        self.tree_search.column("id", width=0, stretch=False)
        self.tree_search.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.tree_search.bind("<Double-1>", self.on_add_label_from_search)
        self.tree_search.bind("<Button-3>", self.on_search_right_click)
        self.tree_search.bind("<Motion>", self.on_tree_hover)
        self.tree_search.bind("<Leave>", self.on_tree_leave)
        self.tree_search.bind("<MouseWheel>", self.on_search_scroll)
        self.tree_search.bind("<Button-4>", self.on_search_scroll)
        self.tree_search.bind("<Button-5>", self.on_search_scroll)
        
        self.tooltip = ToolTip(self.tree_search)
        tk.Label(self.frame_search, text="(Right-Click to Derive | Dbl-Click Add)", font=("Arial", 8), bg="#f0f0f0").pack(pady=2)

        self.frame_project = tk.LabelFrame(self.sidebar_paned, text="2. My Labels", bg="#f0f0f0", font=("Arial", 10, "bold"))
        self.sidebar_paned.add(self.frame_project, minsize=300)
        self.tree_labels = ttk.Treeview(self.frame_project, columns=("id", "total", "current"), show="tree headings", selectmode="browse")
        self.tree_labels.heading("#0", text="Label Name"); self.tree_labels.heading("id", text="ID"); 
        self.tree_labels.heading("total", text="All"); self.tree_labels.heading("current", text="Now")
        self.tree_labels.column("#0", width=140); self.tree_labels.column("id", width=40, anchor="center")
        self.tree_labels.column("total", width=40, anchor="center"); self.tree_labels.column("current", width=40, anchor="center")
        self.tree_labels.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.tree_labels.bind("<<TreeviewSelect>>", self.on_project_label_select)
        self.tree_labels.bind("<Delete>", self.on_delete_label)
        self.lbl_dataset_stats = tk.Label(self.frame_project, text="Dataset: 0 Labels | 0 Boxes", bg="#e0e0e0", fg="#333", font=("Arial", 9))
        self.lbl_dataset_stats.pack(side=tk.BOTTOM, fill=tk.X)
        self.lbl_active = tk.Label(self.frame_project, text="Active: None", bg="#333", fg="white", pady=8, font=("Arial", 11, "bold"))
        self.lbl_active.pack(side=tk.BOTTOM, fill=tk.X)

        # --- Right Sidebar Components (Gallery) ---
        tk.Label(self.right_sidebar, text="Gallery Preview", font=("Arial", 10, "bold"), bg="#f0f0f0").pack(pady=5)
        
        # Size Slider
        self.gallery_scale = tk.Scale(self.right_sidebar, from_=50, to=200, orient=tk.HORIZONTAL, bg="#f0f0f0", label="Thumb Size")
        self.gallery_scale.set(100)
        self.gallery_scale.pack(fill=tk.X, padx=5)
        self.gallery_scale.bind("<ButtonRelease-1>", self.populate_gallery) # Refresh on release

        # Canvas for scrolling
        self.gallery_canvas = tk.Canvas(self.right_sidebar, bg="#e0e0e0")
        self.gallery_scrollbar = ttk.Scrollbar(self.right_sidebar, orient="vertical", command=self.gallery_canvas.yview)
        self.gallery_scroll_frame = tk.Frame(self.gallery_canvas, bg="#e0e0e0")

        self.gallery_scroll_frame.bind(
            "<Configure>",
            lambda e: self.gallery_canvas.configure(scrollregion=self.gallery_canvas.bbox("all"))
        )
        self.gallery_window = self.gallery_canvas.create_window((0, 0), window=self.gallery_scroll_frame, anchor="nw")
        
        self.gallery_canvas.configure(yscrollcommand=self.gallery_scrollbar.set)
        
        self.gallery_scrollbar.pack(side="right", fill="y")
        self.gallery_canvas.pack(side="left", fill="both", expand=True)

        # Enable mousewheel for gallery
        self.gallery_canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # --- Center Toolbar ---
        self.toolbar = tk.Frame(self.content, bd=1, relief=tk.RAISED)
        self.toolbar.pack(side=tk.TOP, fill=tk.X)
        tk.Button(self.toolbar, text="Open Folder", command=self.load_directory).pack(side=tk.LEFT, padx=5)
        self.btn_save = tk.Button(self.toolbar, text="Save (Ctrl+S)", command=self.save_labels, bg="#ddffdd")
        self.btn_save.pack(side=tk.LEFT, padx=10)
        
        # Delete Button (NEW)
        self.btn_delete = tk.Button(self.toolbar, text="Delete Img", command=self.delete_current_image, bg="#ffdddd", fg="red")
        self.btn_delete.pack(side=tk.LEFT, padx=10)

        self.btn_prev = tk.Button(self.toolbar, text="<", state=tk.DISABLED, command=self.prev_image)
        self.btn_prev.pack(side=tk.LEFT, padx=2)
        self.lbl_counter = tk.Label(self.toolbar, text="0/0")
        self.lbl_counter.pack(side=tk.LEFT, padx=5)
        self.btn_next = tk.Button(self.toolbar, text=">", state=tk.DISABLED, command=self.next_image)
        self.btn_next.pack(side=tk.LEFT, padx=2)
        
        tk.Frame(self.toolbar, width=1, bd=1, relief=tk.SUNKEN, bg="gray").pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=2)
        self.lbl_unique = tk.Label(self.toolbar, text="Unique: 0 | Total: 0", font=("Arial", 10, "bold"), fg="#333")
        self.lbl_unique.pack(side=tk.LEFT, padx=5)

        self.canvas = tk.Canvas(self.content, bg="#333333")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Bindings
        self.canvas.bind("<ButtonPress-1>", self.on_left_down)
        self.canvas.bind("<B1-Motion>", self.on_left_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_left_up)
        self.canvas.bind("<ButtonPress-3>", self.on_right_down)
        self.canvas.bind("<B3-Motion>", self.on_right_drag)
        self.canvas.bind("<Double-Button-1>", self.on_double_click)

        self.canvas.bind("<MouseWheel>", self.on_zoom) # Canvas specific zoom
        self.canvas.bind("<Button-4>", self.on_zoom)
        self.canvas.bind("<Button-5>", self.on_zoom)
        
        # 2. Global Bindings
        self.root.bind("<Delete>", self.delete_rect_or_label)
        self.root.bind("<Control-s>", lambda e: self.save_labels())
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # 3. Gallery Scroll Bindings (Global hook to catch mouse over sidebar)
        # We bind to all MouseWheel events and filter by cursor position
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        self.root.bind_all("<Button-4>", self._on_mousewheel)
        self.root.bind_all("<Button-5>", self._on_mousewheel)
        
        self.root.bind("<Delete>", self.delete_rect_or_label)
        self.root.bind("<Control-s>", lambda e: self.save_labels())

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def _on_mousewheel(self, event):
        # 1. Check if mouse is over the Gallery Sidebar
        try:
            x, y = self.root.winfo_pointerxy()
            widget = self.root.winfo_containing(x, y)
            # Only scroll if we are strictly over the sidebar
            if not widget or not str(widget).startswith(str(self.right_sidebar)):
                return
        except:
            return

        # 2. Determine scroll direction (Windows/Mac vs Linux)
        scroll_dir = 0
        if event.num == 5 or event.delta < 0:
            scroll_dir = 1  # Scroll Down
        elif event.num == 4 or event.delta > 0:
            scroll_dir = -1 # Scroll Up
            
        if scroll_dir != 0:
            self.gallery_canvas.yview_scroll(scroll_dir, "units")

    # --- Feature 3: Non-blocking Notification ---
    def show_toast(self, message, duration=2000):
        toast = tk.Label(self.root, text=message, background="#333333", foreground="#ffffff", padx=15, pady=10, relief=tk.FLAT, font=("Arial", 12))
        toast.place(relx=0.5, rely=0.9, anchor=tk.CENTER)
        self.root.after(duration, toast.destroy)

    # --- Feature 1: Delete Logic ---
    def delete_current_image(self):
        if not self.image_list: return
        
        current_path = self.image_list[self.current_img_index]
        fname = os.path.basename(current_path)
        
        # Confirm
        if not messagebox.askyesno("Delete Image", f"Are you sure you want to permanently delete:\n\n{fname}\n\nThis will also delete the label file."):
            return

        try:
            # Delete Image
            os.remove(current_path)
            
            # Delete Label
            label_path = os.path.join(self.base_dir, "labels", os.path.splitext(fname)[0] + ".txt")
            if os.path.exists(label_path):
                os.remove(label_path)
            
            # Remove from internal memory
            if fname in self.all_rects:
                del self.all_rects[fname]
            self.image_list.pop(self.current_img_index)
            
            # Adjust index
            if self.current_img_index >= len(self.image_list):
                self.current_img_index = max(0, len(self.image_list) - 1)
            
            # Refresh
            if not self.image_list:
                self.original_image = None
                self.canvas.delete("all")
                self.lbl_counter.config(text="0/0")
            else:
                self.load_current_image()
            
            # Update Gallery
            self.populate_gallery()
            self.update_label_stats()
            self.show_toast("Image and label deleted")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to delete: {str(e)}")

    # --- Feature 2: Gallery Logic ---
    def populate_gallery(self, event=None):
        # Clear existing
        for widget in self.gallery_scroll_frame.winfo_children():
            widget.destroy()
        self.gallery_thumbs = {}
        
        if not self.image_list: return

        size = self.gallery_scale.get()
        cols = max(1, int(self.right_sidebar.winfo_width() / (size + 10)))
        
        # Limit preview to 100 images to prevent freezing if folder is huge
        # or implement simple pagination if needed. For now, simple loop.
        row = 0
        col = 0
        
        # Note: Loading hundreds of images might freeze UI. 
        # For production, this should be threaded. 
        # Here we limit to first 50 or current window for safety or just load all if small.
        # Let's load all but catch exceptions.
        
        for idx, img_path in enumerate(self.image_list):
            try:
                # Basic thumbnail creation
                im = Image.open(img_path)
                im.thumbnail((size, size))
                ph = ImageTk.PhotoImage(im)
                
                self.gallery_thumbs[idx] = ph # Keep reference
                
                # Container for border highlighting
                f = tk.Frame(self.gallery_scroll_frame, bd=2, relief=tk.FLAT)
                if idx == self.current_img_index:
                    f.config(bg="blue") # Highlight active
                else:
                    f.config(bg="#e0e0e0")

                lbl = tk.Label(f, image=ph, bg="black")
                lbl.pack(padx=2, pady=2)
                
                # Bind click
                lbl.bind("<Button-1>", lambda e, i=idx: self.go_to_image(i))
                
                f.grid(row=row, column=col, padx=2, pady=2)
                
                col += 1
                if col >= cols:
                    col = 0
                    row += 1
                    
            except Exception as e:
                pass

    def go_to_image(self, index):
        self.current_img_index = index
        self.load_current_image()

    def update_gallery_highlight(self):
        # Update the border color of the gallery items based on current index
        children = self.gallery_scroll_frame.winfo_children()
        for i, widget in enumerate(children):
            if i == self.current_img_index:
                widget.config(bg="blue")
            else:
                widget.config(bg="#e0e0e0")

    # --- Rest of Existing Logic with Small Updates ---

    def on_search_right_click(self, event):
        item_iid = self.tree_search.identify_row(event.y)
        if not item_iid: return
        self.tree_search.selection_set(item_iid)
        vals = self.tree_search.item(item_iid)['values']
        name = self.tree_search.item(item_iid)['text']
        i_id = vals[0]
        DeriveItemPopup(self.root, i_id, name, self.api_base)

    def on_search_change(self, var, index, mode):
        if self.search_job: self.root.after_cancel(self.search_job)
        self.search_job = self.root.after(400, self.perform_search)

    def on_search_scroll(self, event):
        if self.search_loading or not self.search_has_more: return
        try:
            if self.tree_search.yview()[1] >= 0.95:
                self.fetch_search_page()
        except Exception: pass

    def fetch_search_page(self):
        self.search_loading = True
        try:
            params = {'search': self.current_query, 'page': self.search_page}
            r = requests.get(self.api_base, params=params, timeout=1)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict) and 'results' in data:
                    res = data['results']
                    self.search_has_more = data.get('next') is not None
                else:
                    res = data
                    self.search_has_more = False 
                if not res: self.search_has_more = False
                for item in res:
                    i_id = item.get('id')
                    name = item.get('name', 'Unknown')
                    self.label_map[i_id] = name
                    if 'image' in item: self.label_images[i_id] = item['image']
                    if not self.tree_search.exists(f"search_{i_id}"):
                        self.tree_search.insert("", "end", iid=f"search_{i_id}", text=name, values=(i_id,))
                if self.search_has_more: self.search_page += 1
            else: self.search_has_more = False
        except Exception: pass
        finally: self.search_loading = False

    def perform_search(self):
        query = self.search_var.get().strip()
        self.current_query = query
        self.search_page = 1
        self.search_has_more = True
        self.search_loading = False
        for item in self.tree_search.get_children(): self.tree_search.delete(item)
        if query: self.fetch_search_page()
        for item in self.tree_labels.get_children(): self.tree_labels.delete(item)
        total_counts, current_counts = self.get_stats_dicts()
        for lid in self.project_labels:
            name = self.label_map.get(lid, str(lid))
            if not query or query.lower() in name.lower():
                tot = total_counts.get(lid, 0)
                cur = current_counts.get(lid, 0)
                self.tree_labels.insert("", "end", iid=str(lid), text=name, values=(lid, tot, cur))

    def get_stats_dicts(self):
        t_counts = {}
        for rects in self.all_rects.values():
            for r in rects: t_counts[r[4]] = t_counts.get(r[4], 0) + 1
        c_counts = {}
        for r in self.rects: c_counts[r[4]] = c_counts.get(r[4], 0) + 1
        return t_counts, c_counts

    def update_label_stats(self):
        total_counts = {}
        folder_total_boxes = 0
        for rects in self.all_rects.values():
            folder_total_boxes += len(rects)
            for r in rects:
                lid = r[4]
                total_counts[lid] = total_counts.get(lid, 0) + 1
        folder_unique_labels = len(total_counts)
        current_counts = {}
        for r in self.rects:
            lid = r[4]
            current_counts[lid] = current_counts.get(lid, 0) + 1
        self.lbl_dataset_stats.config(text=f"Dataset Total: {folder_unique_labels} Unique Labels | {folder_total_boxes} Boxes")
        current_unique = len(current_counts)
        current_total = len(self.rects)
        self.lbl_unique.config(text=f"Image Unique: {current_unique} | Image Total: {current_total}")
        for item in self.tree_labels.get_children():
            lid = int(self.tree_labels.item(item)['values'][0])
            self.tree_labels.item(item, values=(lid, total_counts.get(lid, 0), current_counts.get(lid, 0)))

    def on_tree_hover(self, event):
        item_iid = self.tree_search.identify_row(event.y)
        if not item_iid:
            self.tooltip.hidetip()
            return
        
        try:
            # 1. Get ID and URL
            val_data = self.tree_search.item(item_iid)['values']
            if not val_data: return
            
            i_id = int(val_data[0])
            url = self.label_images.get(i_id)
            
            if not url:
                self.tooltip.hidetip()
                return

            # 2. Check Cache
            if url in self.image_cache:
                # Cache HIT: Show immediately
                root_x = self.tree_search.winfo_pointerx()
                root_y = self.tree_search.winfo_pointery()
                self.tooltip.showtip(self.image_cache[url], root_x, root_y)
            
            else:
                # Cache MISS: Fetch in background
                # Initialize a tracking set if it doesn't exist (prevents spamming requests)
                if not hasattr(self, 'pending_downloads'):
                    self.pending_downloads = set()
                
                if url not in self.pending_downloads:
                    self.pending_downloads.add(url)
                    # Start thread
                    threading.Thread(target=self._fetch_preview, args=(url,), daemon=True).start()
        except Exception as e:
            print(f"Hover Error: {e}")
            self.tooltip.hidetip()

    def _fetch_preview(self, url):
        """Background thread worker: Downloads and resizes image."""
        try:
            response = requests.get(url, timeout=3)
            if response.status_code == 200:
                image_bytes = io.BytesIO(response.content)
                pil_img = Image.open(image_bytes)
                pil_img.thumbnail((300, 300)) # Resize in thread to save UI CPU
                
                # Pass PIL image to main thread (Tkinter objects must be created on main thread)
                self.root.after(0, lambda: self._on_preview_ready(url, pil_img))
        except Exception as e:
            print(f"Download Error: {e}")
        finally:
            # Remove from pending set safely on main thread
            self.root.after(0, lambda: self.pending_downloads.discard(url))

    def _on_preview_ready(self, url, pil_img):
        """Main thread callback: Updates cache and shows tooltip if still hovering."""
        
        # --- NEW: Enforce Cache Limit ---
        # If cache is full, remove the oldest item (the first one inserted)
        if len(self.image_cache) >= self.CACHE_LIMIT:
            oldest_key = next(iter(self.image_cache))
            self.image_cache.pop(oldest_key)
        # --------------------------------
        
        # Convert to Tkinter image
        tk_img = ImageTk.PhotoImage(pil_img)
        self.image_cache[url] = tk_img
        
        # Check if mouse is still hovering over the tree widget
        try:
            x, y = self.tree_search.winfo_pointerxy()
            
            # Only proceed if mouse is actually over the tree widget
            if self.root.winfo_containing(x, y) != self.tree_search:
                return

            # Calculate which row is under the mouse now
            wy = y - self.tree_search.winfo_rooty()
            item_iid = self.tree_search.identify_row(wy)
            
            if item_iid:
                val_data = self.tree_search.item(item_iid)['values']
                if val_data:
                    current_id = int(val_data[0])
                    current_url = self.label_images.get(current_id)
                    
                    # Only show if the user is still looking at the same item
                    if current_url == url:
                        self.tooltip.showtip(tk_img, x, y)
        except Exception:
            pass

    def on_tree_leave(self, event): self.tooltip.hidetip()

    def add_label_to_project(self, i_id, name):
        i_id = int(i_id)
        self.label_map[i_id] = name
        if i_id not in self.project_labels:
            self.project_labels.append(i_id)
            q = self.search_var.get().lower()
            if not q or q in name.lower():
                self.tree_labels.insert("", "end", iid=str(i_id), text=name, values=(i_id, 0, 0))
        if self.tree_labels.exists(str(i_id)):
            self.tree_labels.selection_set(str(i_id))
            self.tree_labels.see(str(i_id))
        self.set_active_label(i_id, name)
        self.update_label_stats()

    def on_add_label_from_search(self, event):
        sel = self.tree_search.selection()
        if not sel: return
        item = self.tree_search.item(sel[0])
        self.add_label_to_project(item['values'][0], item['text'])

    def on_project_label_select(self, event):
        sel = self.tree_labels.selection()
        if not sel: return
        i_id = int(self.tree_labels.item(sel[0])['values'][0])
        name = self.tree_labels.item(sel[0])['text']
        self.set_active_label(i_id, name)
        if self.current_rect_idx is not None:
            self.rects[self.current_rect_idx][4] = i_id
            self.redraw()
            self.update_label_stats()

    def set_active_label(self, i_id, name):
        self.active_label_id = i_id
        self.active_label_name = name
        self.last_used_id = i_id
        self.lbl_active.config(text=f"Active: {name} ({i_id})")

    def delete_rect_or_label(self, event):
        if self.root.focus_get() == self.tree_labels: self.on_delete_label(event)
        else: self.delete_selected_rect(event)

    def on_delete_label(self, event):
        sel = self.tree_labels.selection()
        if not sel: return
        sid = sel[0]; label_id = int(sid)
        if not messagebox.askyesno("Delete", f"Remove '{self.tree_labels.item(sid)['text']}' and all its boxes?"): return
        self.tree_labels.delete(sid)
        if label_id in self.project_labels: self.project_labels.remove(label_id)
        for fname, r_list in self.all_rects.items():
            self.all_rects[fname] = [r for r in r_list if r[4] != label_id]
        fname = os.path.basename(self.image_list[self.current_img_index])
        self.rects = self.all_rects[fname]
        if self.active_label_id == label_id:
            self.active_label_id = None; self.lbl_active.config(text="Active: None")
        self.redraw(); self.update_label_stats()

    def save_labels(self):
        if not self.base_dir: return
        lbl_dir = os.path.join(self.base_dir, "labels")
        if not os.path.exists(lbl_dir): os.makedirs(lbl_dir)
        count = 0
        for img_path in self.image_list:
            fname = os.path.basename(img_path)
            if fname not in self.all_rects: continue
            rects = self.all_rects[fname]
            save_path = os.path.join(lbl_dir, os.path.splitext(fname)[0] + ".txt")
            if not rects: 
                open(save_path, 'w').close(); continue
            with Image.open(img_path) as im: iw, ih = im.size
            with open(save_path, 'w') as f:
                for r in rects:
                    x1, y1, x2, y2, cls_id = r
                    x1, x2 = max(0, min(iw, x1)), max(0, min(iw, x2))
                    y1, y2 = max(0, min(ih, y1)), max(0, min(ih, y2))
                    w, h = abs(x2-x1), abs(y2-y1)
                    cx, cy = min(x1,x2)+w/2, min(y1,y2)+h/2
                    f.write(f"{cls_id} {cx/iw:.6f} {cy/ih:.6f} {w/iw:.6f} {h/ih:.6f}\n")
            count += 1
        
        json_path = os.path.join(self.base_dir, "notes.json")
        try:
            categories = [{"id": lid, "name": self.label_map.get(lid, str(lid))} for lid in self.project_labels]
            with open(json_path, 'w') as f: json.dump({"categories": categories}, f, indent=4)
        except Exception as e: messagebox.showerror("Error", f"Failed to save notes.json: {e}")
        
        # Use Toast instead of messagebox
        self.show_toast(f"Saved {count} images & notes.json")

    def load_directory(self):
        d = filedialog.askdirectory()
        if not d: return
        self.base_dir = d
        img_dir = os.path.join(d, "images")
        if not os.path.exists(img_dir): img_dir = d 
        self.image_list = sorted([os.path.join(img_dir, f) for f in os.listdir(img_dir) if f.lower().endswith((".jpg",".png"))])
        if not self.image_list: return
        self.load_local_classes(d)
        self.load_existing_labels(d)
        self.current_img_index = 0
        self.load_current_image()
        self.populate_gallery() # Load gallery

    def load_local_classes(self, root_dir):
        for item in self.tree_labels.get_children(): self.tree_labels.delete(item)
        self.project_labels = []
        try:
            with open(os.path.join(root_dir, "notes.json"), 'r') as f:
                for item in json.load(f).get("categories", []):
                    self.add_label_to_project(item['id'], item['name'])
        except: pass

    def load_existing_labels(self, root_dir):
        lbl_dir = os.path.join(root_dir, "labels")
        self.all_rects = {}
        for img_path in self.image_list: self.all_rects[os.path.basename(img_path)] = []
        if not os.path.exists(lbl_dir): return
        for img_path in self.image_list:
            fname = os.path.basename(img_path)
            txt_path = os.path.join(lbl_dir, os.path.splitext(fname)[0] + ".txt")
            if os.path.exists(txt_path):
                with Image.open(img_path) as im: w, h = im.size
                rects = []
                with open(txt_path, 'r') as f:
                    for line in f:
                        parts = line.split()
                        if len(parts) >= 5:
                            cls_id = int(parts[0])
                            if cls_id not in self.project_labels:
                                self.add_label_to_project(cls_id, self.label_map.get(cls_id, str(cls_id)))
                            cnx, cny, nw, nh = map(float, parts[1:5])
                            x1 = (cnx-nw/2)*w; y1 = (cny-nh/2)*h; x2 = (cnx+nw/2)*w; y2 = (cny+nh/2)*h
                            rects.append([x1, y1, x2, y2, cls_id])
                self.all_rects[fname] = rects
        self.update_label_stats()

    def load_current_image(self):
        fname = os.path.basename(self.image_list[self.current_img_index])
        self.original_image = Image.open(self.image_list[self.current_img_index])
        if fname not in self.all_rects: self.all_rects[fname] = []
        self.rects = self.all_rects[fname]
        self.current_rect_idx = None
        self.scale = 1.0; self.offset_x = 0; self.offset_y = 0
        self.lbl_counter.config(text=f"{self.current_img_index+1}/{len(self.image_list)} : {fname}")
        self.btn_prev.config(state=tk.NORMAL if self.current_img_index > 0 else tk.DISABLED)
        self.btn_next.config(state=tk.NORMAL if self.current_img_index < len(self.image_list)-1 else tk.DISABLED)
        self.update_label_stats()
        self.redraw()
        self.update_gallery_highlight()
    
    def next_image(self):
        if self.current_img_index < len(self.image_list)-1: self.current_img_index+=1; self.load_current_image()
    def prev_image(self):
        if self.current_img_index > 0: self.current_img_index-=1; self.load_current_image()
    
    def on_zoom(self, event):
        try:
            x, y = self.root.winfo_pointerxy()
            widget = self.root.winfo_containing(x, y)
            if widget and str(widget).startswith(str(self.right_sidebar)):
                return
        except:
            pass

        if not self.original_image: return

        # 2. Calculate Zoom Factor
        # Windows/Mac use event.delta. Linux uses event.num (4=UP, 5=DOWN)
        if event.num == 4 or event.delta > 0:
            factor = 1.1
        elif event.num == 5 or event.delta < 0:
            factor = 0.9
        else:
            return # No movement

        # 3. Apply Zoom
        mx, my = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        ix, iy = self.screen_to_image(mx, my)
        self.scale = max(0.1, min(self.scale * factor, 20.0))
        self.offset_x = mx - ix * self.scale
        self.offset_y = my - iy * self.scale
        self.redraw()

    def on_right_down(self, e): self.start_x, self.start_y = e.x, e.y
    def on_right_drag(self, e): self.offset_x += e.x - self.start_x; self.offset_y += e.y - self.start_y; self.start_x, self.start_y = e.x, e.y; self.redraw()
    
    def on_left_down(self, event):
        if not self.original_image: return
        sx, sy = event.x, event.y
        ix, iy = self.screen_to_image(sx, sy)
        target = None; handle = None
        for i in reversed(range(len(self.rects))):
            if self.is_near_handle(sx, sy, i): handle = self.get_handle_idx(sx, sy, i); target = i; break
        if target is None: target = self.get_rect_at(sx, sy)
        if target is not None:
            self.current_rect_idx = target
            lid = self.rects[target][4]
            if str(lid) in self.tree_labels.get_children(): self.tree_labels.selection_set(str(lid)); self.tree_labels.see(str(lid))
            self.set_active_label(lid, self.label_map.get(lid, str(lid)))
            self.drag_action = f'resize_{handle}' if handle is not None else 'move_rect'
            if handle is None: self.start_x, self.start_y = ix, iy
        else:
            self.current_rect_idx = len(self.rects)
            use_id = self.active_label_id if self.active_label_id is not None else (self.last_used_id if self.last_used_id else 0)
            self.rects.append([ix, iy, ix, iy, use_id])
            self.drag_action = 'draw_new'
        self.redraw()
    
    def on_left_drag(self, e):
        if not self.drag_action: return
        ix, iy = self.screen_to_image(e.x, e.y)
        r = self.rects[self.current_rect_idx]
        if self.drag_action == 'draw_new': r[2], r[3] = ix, iy
        elif self.drag_action == 'move_rect':
            dx, dy = ix-self.start_x, iy-self.start_y
            r[0]+=dx; r[1]+=dy; r[2]+=dx; r[3]+=dy
            self.start_x, self.start_y = ix, iy
        elif 'resize' in self.drag_action:
            h = int(self.drag_action.split('_')[1])
            if h==0: r[0],r[1]=ix,iy
            elif h==1: r[2],r[1]=ix,iy
            elif h==2: r[2],r[3]=ix,iy
            elif h==3: r[0],r[3]=ix,iy
        self.redraw()
    
    def on_left_up(self, event):
        if self.current_rect_idx is not None:
            r = self.rects[self.current_rect_idx]
            r[0], r[2] = min(r[0], r[2]), max(r[0], r[2])
            r[1], r[3] = min(r[1], r[3]), max(r[1], r[3])
            if abs(r[2]-r[0]) < 2 or abs(r[3]-r[1]) < 2:
                self.rects.pop(self.current_rect_idx)
            if self.drag_action == 'draw_new':
                self.current_rect_idx = None
            self.update_label_stats()
        self.drag_action = None
        self.redraw()

    def delete_selected_rect(self, e):
        if self.current_rect_idx is not None: self.rects.pop(self.current_rect_idx); self.current_rect_idx = None; self.update_label_stats(); self.redraw()
    def on_double_click(self, e): self.delete_selected_rect(e)
    def screen_to_image(self, sx, sy): return (sx-self.offset_x)/self.scale, (sy-self.offset_y)/self.scale
    def image_to_screen(self, ix, iy): return (ix*self.scale)+self.offset_x, (iy*self.scale)+self.offset_y
    def is_near_handle(self, sx, sy, i): return self.get_handle_idx(sx, sy, i) is not None
    def get_handle_idx(self, sx, sy, i):
        r = self.rects[i]; coords = [(r[0],r[1]), (r[2],r[1]), (r[2],r[3]), (r[0],r[3])]
        for idx, (ix, iy) in enumerate(coords):
            hx, hy = self.image_to_screen(ix, iy)
            if abs(sx-hx) < self.HANDLE_SIZE+2 and abs(sy-hy) < self.HANDLE_SIZE+2: return idx
        return None
    def get_rect_at(self, sx, sy):
        img_x, img_y = self.screen_to_image(sx, sy)
        for i in reversed(range(len(self.rects))):
            r = self.rects[i]
            if r[0] <= img_x <= r[2] and r[1] <= img_y <= r[3]: return i
        return None
    def redraw(self):
        self.canvas.delete("all")
        if not self.original_image: return
        l, t = self.screen_to_image(0, 0); r, b = self.screen_to_image(self.canvas.winfo_width(), self.canvas.winfo_height())
        l = max(0, int(l)); t = max(0, int(t)); r = min(self.original_image.width, int(r)+1); b = min(self.original_image.height, int(b)+1)
        if r>l and b>t:
            img = self.original_image.crop((l,t,r,b))
            dw, dh = int((r-l)*self.scale), int((b-t)*self.scale)
            self.tk_image = ImageTk.PhotoImage(img.resize((dw, dh), Image.NEAREST))
            self.canvas.create_image(self.image_to_screen(l,t), anchor=tk.NW, image=self.tk_image)
        for i, rect_data in enumerate(self.rects):
            x1, y1, x2, y2, lbl_id = rect_data
            sx1, sy1 = self.image_to_screen(x1, y1); sx2, sy2 = self.image_to_screen(x2, y2)
            color, w = ("red", 2) if i != self.current_rect_idx else ("cyan", 3)
            self.canvas.create_rectangle(sx1, sy1, sx2, sy2, outline=color, width=w)
            self.canvas.create_text(sx1, sy1-10, text=self.label_map.get(lbl_id, str(lbl_id)), fill=color, anchor=tk.SW, font=("Arial", 10, "bold"))
            if i == self.current_rect_idx:
                s = self.HANDLE_SIZE/2
                for hx, hy in [(sx1,sy1), (sx2,sy1), (sx2,sy2), (sx1,sy2)]: self.canvas.create_rectangle(hx-s, hy-s, hx+s, hy+s, fill="yellow", outline="black")

    def on_closing(self):
        if not self.base_dir or not self.image_list:
            self.root.destroy()
            return
        result = messagebox.askyesnocancel("Quit", "Do you want to save your changes before quitting?")
        if result is True:
            self.save_labels()
            self.root.destroy()
        elif result is False:
            self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ImageEditor(root)
    root.mainloop()
