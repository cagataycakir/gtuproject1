#!/bin/python3

import customtkinter as ctk
from tkinter import filedialog, messagebox
import tkinter
from functools import partial
import json
import os
from threading import Thread

# IMPORT THE NEW MODULE
from training_manager import TrainingManager
from image_scraper import ImageScraperWindow

class CollapsibleClassFrame(ctk.CTkFrame):
    def __init__(self, parent, class_name, count, folders_data, remove_callback, parent_app, class_id=None):
        super().__init__(parent, fg_color="transparent")
        self.class_name = class_name
        self.total_count = count
        self.folders_data = folders_data 
        self.remove_callback = remove_callback
        self.parent_app = parent_app 
        self.class_id = class_id
        self.expanded = False

        self.default_header_color = ("gray85", "gray25")
        self.warning_header_color = ("#ffcccc", "#550000") 

        self.header_frame = ctk.CTkFrame(self, height=40, fg_color=self.default_header_color)
        self.header_frame.pack(fill="x", pady=2)
        
        self.scrape_btn = ctk.CTkButton(
            self.header_frame, 
            text="Scrape", 
            width=60, 
            fg_color="#E0A800", 
            hover_color="#B08800", 
            command=self.on_scrape
        )
        self.scrape_btn.pack(side="right", padx=5)

        self.toggle_btn = ctk.CTkButton(
            self.header_frame, 
            text=f"+ {self.class_name}", 
            anchor="w", 
            fg_color="transparent", 
            text_color=("black", "white"),
            hover_color=("gray70", "gray30"),
            command=self.toggle,
            font=("Arial", 12, "bold")
        )
        self.toggle_btn.pack(side="left", fill="x", expand=True, padx=5)
        
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.build_content()
        self.update_header_text()

    def on_scrape(self):
        prefix = self.class_id if self.class_id else self.class_name
        self.parent_app.open_scraper(self.class_name, filename_prefix=prefix)

    def update_header_text(self):
        active_count = 0
        for f_info in self.folders_data:
            key = f"{self.class_name}::{f_info['path']}"
            if key in self.parent_app.settings_store:
                usage_pct = self.parent_app.settings_store[key]['usage']
                active_count += int(f_info['count'] * (usage_pct / 100.0))
            else:
                active_count += f_info['count']
        
        display_text = f"+ {self.class_name} ({active_count} / {self.total_count})"
        if self.expanded:
            display_text = f"- {self.class_name} ({active_count} / {self.total_count})"
        self.toggle_btn.configure(text=display_text)

        try:
            min_limit = int(self.parent_app.min_samples_var.get())
        except ValueError:
            min_limit = 0

        if active_count < min_limit:
            self.header_frame.configure(fg_color=self.warning_header_color)
        else:
            self.header_frame.configure(fg_color=self.default_header_color)

    def build_content(self):
        for f_info in self.folders_data:
            folder_path = f_info['path']
            count_in_folder = f_info['count']
            
            store_key = f"{self.class_name}::{folder_path}"
            
            if store_key not in self.parent_app.settings_store:
                self.parent_app.settings_store[store_key] = {
                    'usage': 100.0,
                    'split': 70.0
                }
            
            stored_vals = self.parent_app.settings_store[store_key]

            row = ctk.CTkFrame(self.content_frame, border_width=0, fg_color=("gray90", "gray20"))
            row.pack(fill="x", pady=2, padx=10)

            name_frame = ctk.CTkFrame(row, fg_color="transparent", width=200)
            name_frame.pack(side="left", padx=5)
            
            rem_btn = ctk.CTkButton(name_frame, text="x", width=20, height=20, fg_color="#ff5555", hover_color="#cc0000",
                                    command=partial(self.remove_callback, folder_path))
            rem_btn.pack(side="left", padx=(0, 5))
            
            disp_name = os.path.basename(folder_path)
            if len(disp_name) > 20: disp_name = disp_name[:17] + "..."
            ctk.CTkLabel(name_frame, text=disp_name, anchor="w").pack(side="left")

            usage_frame = ctk.CTkFrame(row, fg_color="transparent")
            usage_frame.pack(side="left", padx=10, fill="x", expand=True)
            
            usage_var = tkinter.DoubleVar(value=stored_vals['usage'])
            
            ctk.CTkLabel(usage_frame, text="Use:", font=("Arial", 10)).pack(side="left")
            usage_slider = ctk.CTkSlider(usage_frame, from_=0, to=100, variable=usage_var, width=100)
            usage_slider.pack(side="left", padx=5)
            
            count_lbl = ctk.CTkLabel(usage_frame, text=f"{int(count_in_folder * (usage_var.get()/100))}", width=40, font=("Arial", 10))
            count_lbl.pack(side="left")
            
            def on_usage_change(val, key=store_key, lbl=count_lbl, total=count_in_folder):
                self.parent_app.settings_store[key]['usage'] = val
                lbl.configure(text=f"{int(total * (val/100))}")
                self.update_header_text() 
                self.parent_app.update_global_stats() 

            usage_slider.configure(command=on_usage_change)

            split_frame = ctk.CTkFrame(row, fg_color="transparent")
            split_frame.pack(side="left", padx=10, fill="x", expand=True)

            split_var = tkinter.DoubleVar(value=stored_vals['split'])

            ctk.CTkLabel(split_frame, text="Train:", font=("Arial", 10)).pack(side="left")
            split_slider = ctk.CTkSlider(split_frame, from_=0, to=100, variable=split_var, width=100)
            split_slider.pack(side="left", padx=5)
            
            split_lbl = ctk.CTkLabel(split_frame, text=f"{split_var.get():.0f}%", width=35, font=("Arial", 10))
            split_lbl.pack(side="left")
            
            def on_split_change(val, key=store_key, lbl=split_lbl):
                self.parent_app.settings_store[key]['split'] = val
                lbl.configure(text=f"{val:.0f}%")

            split_slider.configure(command=on_split_change)

    def toggle(self):
        if self.expanded:
            self.content_frame.pack_forget()
            self.expanded = False
        else:
            self.content_frame.pack(fill="x", expand=True)
            self.expanded = True
        self.update_header_text()


class YoloTrainerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("YOLO Trainer UI")
        self.geometry("1100x900")

        self.yolo_folders = []
        self.settings_store = {} 
        self.class_data = {}
        self.class_frames = [] 
        self.empty_folders = []

        self.active_scroll_frame = None

        self.transfer_model_path = tkinter.StringVar()
        self.single_class_mode = tkinter.BooleanVar(value=False)
        self.tflite_export_mode = tkinter.BooleanVar(value=False) # NEW TFLite var
        self.min_samples_var = tkinter.StringVar(value="10")

        self.model_version_var = tkinter.StringVar(value="v8")
        self.model_size_var = tkinter.StringVar(value="Nano")

        self.custom_settings_vars = {
            "epochs": tkinter.StringVar(value="100"),
            "batch": tkinter.StringVar(value="-1"),
            "imgsz": tkinter.StringVar(value="640"),
            "patience": tkinter.StringVar(value="50"),
            "optimizer": tkinter.StringVar(value="auto"),
            "lr0": tkinter.StringVar(value="0.01"),
            "workers": tkinter.StringVar(value="8"),
            "cache": tkinter.StringVar(value="True"),
        }
        self.custom_settings_enabled = tkinter.BooleanVar(value=False)

        self.create_widgets()
        self.min_samples_var.trace_add("write", self.on_min_limit_change)

    def create_widgets(self):
        # --- Top Bar ---
        self.top_frame = ctk.CTkFrame(self)
        self.top_frame.pack(pady=10, padx=10, fill="x")

        self.add_folder_button = ctk.CTkButton(self.top_frame, text="+ Add Single Folder", command=self.add_folder, width=150)
        self.add_folder_button.pack(side="left", padx=10, pady=10)

        self.add_batch_button = ctk.CTkButton(self.top_frame, text="+ Add Batch (Subfolders)", command=self.add_batch_folders, width=180, fg_color="#3B8ED0")
        self.add_batch_button.pack(side="left", padx=10, pady=10)
        
        limit_frame = ctk.CTkFrame(self.top_frame, fg_color="transparent")
        limit_frame.pack(side="right", padx=20)
        ctk.CTkLabel(limit_frame, text="Min Samples Warning:").pack(side="left", padx=5)
        self.min_limit_entry = ctk.CTkEntry(limit_frame, textvariable=self.min_samples_var, width=60)
        self.min_limit_entry.pack(side="left")

        self.info_label = ctk.CTkLabel(self.top_frame, text="Import folders to see classes.", text_color="gray", font=("Arial", 12, "bold"))
        self.info_label.pack(side="left", padx=10)

        # --- Main List Area ---
        self.main_list_label = ctk.CTkLabel(self, text="Detected Classes (Sorted by Count):", font=("Arial", 14, "bold"), anchor="w")
        self.main_list_label.pack(pady=(0,0), padx=20, fill="x")

        self.global_stats_label = ctk.CTkLabel(self, text="Total Active Items: 0 / 0", font=("Arial", 12), text_color="gray80")
        self.global_stats_label.pack(pady=(0,5), padx=20)

        self.main_scroll_frame = ctk.CTkScrollableFrame(self, label_text="Class List")
        self.main_scroll_frame.pack(pady=5, padx=10, fill="both", expand=True)
        self._setup_scroll_bindings(self.main_scroll_frame)

        # --- Preset Buttons ---
        self.preset_frame = ctk.CTkFrame(self)
        self.preset_frame.pack(pady=5, padx=10, fill="x")
        ctk.CTkButton(self.preset_frame, text="Save Preset", command=self.save_preset).pack(side="left", padx=10, pady=10)
        ctk.CTkButton(self.preset_frame, text="Load Preset", command=self.load_preset).pack(side="left", padx=10, pady=10)

        # --- Training Options ---
        self.training_frame = ctk.CTkFrame(self)
        self.training_frame.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.training_frame, text="Training Type:").pack(side="left", padx=10)
        self.training_type = ctk.CTkSegmentedButton(self.training_frame, values=["New Model", "Transfer Learning"], command=self.toggle_transfer_options)
        self.training_type.set("New Model")
        self.training_type.pack(side="left", padx=10)

        self.transfer_model_frame = ctk.CTkFrame(self)
        ctk.CTkLabel(self.transfer_model_frame, text="Pre-trained Model:").pack(side="left", padx=10, pady=10)
        self.transfer_model_entry = ctk.CTkEntry(self.transfer_model_frame, textvariable=self.transfer_model_path, state="readonly")
        self.transfer_model_entry.pack(side="left", padx=10, pady=10, fill="x", expand=True)
        ctk.CTkButton(self.transfer_model_frame, text="Browse...", command=self.select_transfer_model).pack(side="right", padx=10, pady=10)

        # --- Model Type, Version & Size ---
        self.model_type_frame = ctk.CTkFrame(self)
        self.model_type_frame.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.model_type_frame, text="Model Type:").pack(side="left", padx=10)
        self.model_type_menu = ctk.CTkOptionMenu(
            self.model_type_frame, 
            # REMOVED "Mobile YOLO", only standard types remain
            values=["Object Detection", "Object Classification"],
            command=self.on_model_type_change
        )
        self.model_type_menu.pack(side="left", padx=10)

        # Version
        ctk.CTkLabel(self.model_type_frame, text="Version:").pack(side="left", padx=5)
        self.model_version_menu = ctk.CTkOptionMenu(
            self.model_type_frame,
            values=["v8", "v11"],
            variable=self.model_version_var,
            width=70
        )
        self.model_version_menu.pack(side="left", padx=5)

        # Size
        ctk.CTkLabel(self.model_type_frame, text="Size:").pack(side="left", padx=5)
        self.model_size_menu = ctk.CTkOptionMenu(
            self.model_type_frame,
            values=["Nano", "Small", "Medium", "Large", "Huge"],
            variable=self.model_size_var,
            width=100
        )
        self.model_size_menu.pack(side="left", padx=5)

        # Options Container
        self.checkbox_frame = ctk.CTkFrame(self)
        self.checkbox_frame.pack(pady=5, padx=10, fill="x")

        self.single_class_checkbox = ctk.CTkCheckBox(
            self.checkbox_frame,
            text="Single Class Mode (Ignore Classes)",
            variable=self.single_class_mode,
            onvalue=True, offvalue=False
        )
        # Visible by default for "Object Detection"
        self.single_class_checkbox.pack(side="left", padx=20)

        # NEW TFLITE CHECKBOX
        self.tflite_checkbox = ctk.CTkCheckBox(
            self.checkbox_frame,
            text="Export to TFLite",
            variable=self.tflite_export_mode,
            onvalue=True, offvalue=False
        )
        self.tflite_checkbox.pack(side="left", padx=20)

        # --- Settings ---
        self.custom_settings_frame = ctk.CTkFrame(self)
        self.custom_settings_frame.pack(pady=5, padx=10, fill="x")
        self.custom_settings_checkbox = ctk.CTkCheckBox(
            self.custom_settings_frame,
            text="Custom YOLO Settings",
            variable=self.custom_settings_enabled,
            command=self.toggle_yolo_settings
        )
        self.custom_settings_checkbox.pack(side="left", padx=10)

        self.yolo_settings_frame = ctk.CTkFrame(self)
        self.yolo_settings_frame.grid_columnconfigure(1, weight=1)
        self.yolo_settings_frame.grid_columnconfigure(3, weight=1)
        
        labels = ["Epochs:", "Batch Size:", "Image Size:", "Patience:", "Optimizer:", "Learning Rate (lr0):", "Workers:", "Cache (True/False/disk):"]
        vars_keys = ["epochs", "batch", "imgsz", "patience", "optimizer", "lr0", "workers", "cache"]
        
        for i, (lbl, key) in enumerate(zip(labels, vars_keys)):
            r, c = divmod(i, 2)
            ctk.CTkLabel(self.yolo_settings_frame, text=lbl).grid(row=r, column=c*2, padx=10, pady=5, sticky="w")
            if key == "optimizer":
                ctk.CTkOptionMenu(self.yolo_settings_frame, variable=self.custom_settings_vars[key], values=["auto", "SGD", "Adam", "AdamW"]).grid(row=r, column=c*2+1, padx=10, pady=5, sticky="ew")
            else:
                ctk.CTkEntry(self.yolo_settings_frame, textvariable=self.custom_settings_vars[key]).grid(row=r, column=c*2+1, padx=10, pady=5, sticky="ew")

        self.start_training_button = ctk.CTkButton(self, text="Start Training", command=self.start_training_thread, height=40, font=("Arial", 16, "bold"))
        self.start_training_button.pack(pady=20, padx=20, fill="x")

    def log(self, msg):
        print(msg) 

    def on_min_limit_change(self, *args):
        for frame in self.class_frames:
            frame.update_header_text()
        self.update_global_stats()

    # --- File/Preset Logic ---
    def save_preset(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not file_path: return
        data = {
            "folders": self.yolo_folders,
            "settings_store": self.settings_store,
            "training_type": self.training_type.get(),
            "transfer_model": self.transfer_model_path.get(),
            "model_type": self.model_type_menu.get(),
            "model_version": self.model_version_var.get(),
            "model_size": self.model_size_var.get(),
            "single_class": self.single_class_mode.get(),
            "tflite_export": self.tflite_export_mode.get(),
            "custom_enabled": self.custom_settings_enabled.get(),
            "custom_settings": {k: v.get() for k, v in self.custom_settings_vars.items()},
            "min_samples": self.min_samples_var.get()
        }
        try:
            with open(file_path, 'w') as f: json.dump(data, f, indent=4)
            messagebox.showinfo("Success", "Preset saved.")
        except Exception as e:
            messagebox.showerror("Error", f"Save failed: {e}")

    def load_preset(self):
        file_path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not file_path: return
        try:
            with open(file_path, 'r') as f: data = json.load(f)
            self.yolo_folders = data.get("folders", [])
            self.settings_store = data.get("settings_store", {})
            self.min_samples_var.set(data.get("min_samples", "10"))
            
            self.training_type.set(data.get("training_type", "New Model"))
            self.toggle_transfer_options(self.training_type.get())
            self.transfer_model_path.set(data.get("transfer_model", ""))
            
            self.model_type_menu.set(data.get("model_type", "Object Detection"))
            self.on_model_type_change(self.model_type_menu.get())
            
            self.model_version_var.set(data.get("model_version", "v8"))
            self.model_size_var.set(data.get("model_size", "Nano"))

            self.single_class_mode.set(data.get("single_class", False))
            self.tflite_export_mode.set(data.get("tflite_export", False))
            self.custom_settings_enabled.set(data.get("custom_enabled", False))
            self.toggle_yolo_settings()
            c_settings = data.get("custom_settings", {})
            for k, v in c_settings.items():
                if k in self.custom_settings_vars: self.custom_settings_vars[k].set(v)
            self.analyze_all_folders()
            self.rebuild_main_ui()
            messagebox.showinfo("Success", "Preset loaded.")
        except Exception as e:
            messagebox.showerror("Error", f"Load failed: {e}")

    # --- Scraper Logic ---
    def open_scraper(self, search_term=None, filename_prefix=None):
        ImageScraperWindow(self, self.on_scrape_complete, search_term=search_term, filename_prefix=filename_prefix)

    def on_scrape_complete(self, new_folder_path):
        if new_folder_path not in self.yolo_folders:
            self.yolo_folders.append(new_folder_path)
            self.analyze_all_folders()
            self.rebuild_main_ui()

    # --- Folder Logic ---
    def add_folder(self):
        folder_path = filedialog.askdirectory()
        if not folder_path: return

        if not os.path.exists(os.path.join(folder_path, "labels")):
            messagebox.showerror("Invalid Folder", "The selected folder does not contain a 'labels' subdirectory.\nPlease select a valid YOLO dataset root folder.")
            return

        if folder_path not in self.yolo_folders:
            self.yolo_folders.append(folder_path)
            self.analyze_all_folders() 
            self.rebuild_main_ui()

    def add_batch_folders(self):
        parent_path = filedialog.askdirectory(title="Select Parent Folder")
        if not parent_path: return
        added_count = 0
        try:
            subdirs = [os.path.join(parent_path, d) for d in os.listdir(parent_path) if os.path.isdir(os.path.join(parent_path, d))]
            for d in subdirs:
                if d in self.yolo_folders: continue
                if os.path.isdir(os.path.join(d, "labels")):
                    self.yolo_folders.append(d)
                    added_count += 1
            if added_count > 0:
                self.analyze_all_folders()
                self.rebuild_main_ui()
                messagebox.showinfo("Batch Import", f"Added {added_count} folders.")
            else:
                messagebox.showwarning("Batch Import", "No folders with 'labels' subdirectory found.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed: {e}")

    def remove_folder(self, folder_path):
        if not messagebox.askyesno("Confirm", "Remove this folder?"): return
        if folder_path in self.yolo_folders:
            self.yolo_folders.remove(folder_path)
            self.analyze_all_folders()
            self.rebuild_main_ui()

    def analyze_all_folders(self):
        self.class_data = {}
        self.empty_folders = []

        for folder in self.yolo_folders:
            notes_path = os.path.join(folder, "notes.json")
            id_to_name = {}
            if os.path.exists(notes_path):
                try:
                    with open(notes_path, 'r', encoding='utf-8') as f:
                        for c in json.load(f).get("categories", []):
                            id_to_name[c['id']] = c['name']
                except: pass
            
            folder_class_counts = {}
            labels_dir = os.path.join(folder, "labels")
            has_valid_data = False

            if os.path.exists(labels_dir):
                for filename in os.listdir(labels_dir):
                    if not filename.endswith(".txt"): continue
                    try:
                        with open(os.path.join(labels_dir, filename), "r") as f:
                            for line in f:
                                parts = line.strip().split()
                                if parts:
                                    cid = int(parts[0])
                                    cname = id_to_name.get(cid, f"Unknown_{cid}")
                                    if cname not in folder_class_counts:
                                        folder_class_counts[cname] = {'count': 0, 'id': str(cid)}
                                    folder_class_counts[cname]['count'] += 1
                                    has_valid_data = True
                    except: pass
            
            if not has_valid_data:
                self.empty_folders.append(folder)
            else:
                for cname, info in folder_class_counts.items():
                    count = info['count']
                    cid = info['id']
                    if cname not in self.class_data:
                        self.class_data[cname] = {'count': 0, 'folders': [], 'id': cid}
                    self.class_data[cname]['count'] += count
                    self.class_data[cname]['folders'].append({'path': folder, 'count': count})
        
        self.update_global_stats()

    def update_global_stats(self):
        try:
            min_limit = int(self.min_samples_var.get())
        except ValueError:
            min_limit = 0

        total_items = 0
        total_active_items = 0
        
        total_classes = len(self.class_data)
        active_classes_count = 0

        for cname, data in self.class_data.items():
            class_potential_active = 0
            
            for f_info in data['folders']:
                count = f_info['count']
                total_items += count 
                
                key = f"{cname}::{f_info['path']}"
                if key in self.settings_store:
                    pct = self.settings_store[key]['usage']
                    class_potential_active += int(count * (pct / 100.0))
                else:
                    class_potential_active += count

            if class_potential_active >= min_limit:
                active_classes_count += 1
                total_active_items += class_potential_active
        
        stats_text = (
            f"Folders: {len(self.yolo_folders)} | "
            f"Classes: {active_classes_count}/{total_classes} Active | "
            f"Items: {total_active_items}/{total_items} Active"
        )
        self.info_label.configure(text=stats_text)

    def rebuild_main_ui(self):
        for widget in self.main_scroll_frame.winfo_children():
            widget.destroy()
        
        self.class_frames = []

        if not self.class_data:
            ctk.CTkLabel(self.main_scroll_frame, text="No detected classes found.").pack(pady=20)
        else:
            sorted_classes = sorted(self.class_data.items(), key=lambda item: item[1]['count'], reverse=True)
            for cname, data in sorted_classes:
                c_frame = CollapsibleClassFrame(
                    self.main_scroll_frame, 
                    class_name=cname, 
                    count=data['count'], 
                    folders_data=data['folders'],
                    remove_callback=self.remove_folder,
                    parent_app=self,
                    class_id=data.get('id')
                )
                c_frame.pack(fill="x", pady=2)
                self.class_frames.append(c_frame)
        
        if self.empty_folders:
            ctk.CTkLabel(self.main_scroll_frame, text="--- Folders with No Detected Labels ---", text_color="orange").pack(pady=(20, 5))
            for f in self.empty_folders:
                ef = ctk.CTkFrame(self.main_scroll_frame, fg_color="transparent")
                ef.pack(fill="x", padx=10)
                ctk.CTkLabel(ef, text=os.path.basename(f), text_color="gray").pack(side="left")
                ctk.CTkButton(ef, text="x", width=20, height=20, fg_color="#ff5555", 
                              command=partial(self.remove_folder, f)).pack(side="right")

        self.update_global_stats()

    def on_model_type_change(self, choice):
        # Always show single class checkbox for "Object Detection"
        if choice == "Object Detection":
            self.single_class_checkbox.pack(side="left", padx=20)
        else:
            # Classification
            self.single_class_checkbox.pack_forget()
            self.single_class_mode.set(False)

    def toggle_transfer_options(self, value):
        if value == "Transfer Learning":
            self.transfer_model_frame.pack(pady=10, padx=10, fill="x", after=self.training_frame)
        else:
            self.transfer_model_frame.pack_forget()
            self.transfer_model_path.set("")

    def select_transfer_model(self):
        model_path = filedialog.askopenfilename(filetypes=[("PyTorch Models", "*.pt"), ("All files", "*.*")])
        if model_path: self.transfer_model_path.set(model_path)

    def toggle_yolo_settings(self):
        if self.custom_settings_enabled.get():
            self.yolo_settings_frame.pack(pady=10, padx=10, fill="x", after=self.custom_settings_frame)
        else:
            self.yolo_settings_frame.pack_forget()

    # --- Scrolling ---
    def _setup_scroll_bindings(self, widget):
        widget.bind("<Enter>", lambda e: self._enable_scrolling(widget))
        widget.bind("<Leave>", lambda e: self._disable_scrolling())
    def _enable_scrolling(self, scrollable_frame):
        self.active_scroll_frame = scrollable_frame
        self.bind_all("<MouseWheel>", self._on_mouse_wheel)
        self.bind_all("<Button-4>", self._on_scroll_up)
        self.bind_all("<Button-5>", self._on_scroll_down)
    def _disable_scrolling(self):
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        self.active_scroll_frame = None
    def _on_mouse_wheel(self, event):
        if self.active_scroll_frame:
            try: self.active_scroll_frame._parent_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            except: pass
    def _on_scroll_up(self, event):
        if self.active_scroll_frame: self.active_scroll_frame._parent_canvas.yview_scroll(-1, "units")
    def _on_scroll_down(self, event):
        if self.active_scroll_frame: self.active_scroll_frame._parent_canvas.yview_scroll(1, "units")

    # --- Training ---
    def start_training_thread(self):
        self.start_training_button.configure(state="disabled", text="Training...")
        Thread(target=self.start_training, daemon=True).start()
    
    def training_complete(self):
        self.start_training_button.configure(state="normal", text="Start Training")

    def start_training(self):
        model_type_str = self.model_type_menu.get()
        
        is_single_class_detect = self.single_class_mode.get() and model_type_str == "Object Detection"
        is_classification = model_type_str == "Object Classification"
        is_multi_detect = model_type_str == "Object Detection" and not self.single_class_mode.get()

        # Model Construction
        size_map = {"Nano": "n", "Small": "s", "Medium": "m", "Large": "l", "Huge": "x"}
        ver_map = {"v8": "yolov8", "v11": "yolo11"}
        
        sel_ver = ver_map.get(self.model_version_var.get(), "yolov8")
        sel_size = size_map.get(self.model_size_var.get(), "n")
        
        base_name = f"{sel_ver}{sel_size}"
        default_model = f"{base_name}-cls.pt" if is_classification else f"{base_name}.pt"
        
        user_model = self.transfer_model_path.get() if self.training_type.get() == "Transfer Learning" else None
        final_model_path = user_model if user_model else default_model
        
        self.log(f"Selected Base Model: {final_model_path}")

        # Parse cache setting
        cache_val = self.custom_settings_vars['cache'].get().lower()
        if cache_val == 'true':
            cache_arg = True
        elif cache_val == 'false':
            cache_arg = False
        else:
            cache_arg = 'disk' if 'disk' in cache_val else True

        training_config = {
            'epochs': int(self.custom_settings_vars['epochs'].get()),
            'batch': int(self.custom_settings_vars['batch'].get()),
            'imgsz': int(self.custom_settings_vars['imgsz'].get()),
            'patience': int(self.custom_settings_vars['patience'].get()),
            'optimizer': self.custom_settings_vars['optimizer'].get(),
            'lr0': float(self.custom_settings_vars['lr0'].get()),
            'model_path': final_model_path,
            'workers': int(self.custom_settings_vars['workers'].get()),
            'cache': cache_arg
        }

        min_samples = 10
        try: min_samples = int(self.min_samples_var.get())
        except: pass

        manager = TrainingManager(update_callback=self.log)
        export_tf = self.tflite_export_mode.get()

        try:
            if is_classification:
                manager.start_classification_training(
                    self.yolo_folders, self.settings_store, min_samples, training_config, export_tflite=export_tf
                )
            elif is_single_class_detect:
                manager.start_single_class_training(
                    self.yolo_folders, self.settings_store, min_samples, training_config, export_tflite=export_tf
                )
            elif is_multi_detect:
                 self.log("Multi-class detection training is not yet fully implemented.")
                 
        except Exception as e:
            self.log(f"Error: {e}")
        finally:
            self.after(100, self.training_complete)

if __name__ == "__main__":
    app = YoloTrainerApp()
    app.mainloop()