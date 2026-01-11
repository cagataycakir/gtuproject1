import os
import random
import shutil
import json
import yaml
import cv2
from ultralytics import YOLO

class TrainingManager:
    def __init__(self, update_callback=print):
        self.log = update_callback

    # --- SINGLE CLASS DETECTION ---
    def start_single_class_training(self, folders, settings_store, min_samples, training_config, export_tflite=False):
        self.log("--- Initializing Single Class Detection Mode ---")
        session_name = f"run_detect_single_{random.randint(1000, 9999)}"
        run_dir = os.path.join(os.getcwd(), "runs", session_name)
        self.log(f"Session Directory: {run_dir}")
        
        dirs = self._create_detect_dir_structure(run_dir)
        
        allowed_classes_info = self._get_allowed_classes_info(folders, settings_store, min_samples)
        allowed_names_set = {info['name'] for info in allowed_classes_info}
        
        if not allowed_names_set:
            self.log("Error: No classes meet the minimum sample criteria.")
            return

        total_images = self._process_detect_dataset(folders, dirs, settings_store, allowed_names_set, single_class_mode=True)
        if total_images == 0:
            self.log("Error: No images were valid for training.")
            return

        # Determine YAML name
        if len(allowed_classes_info) == 1:
            yaml_names = [allowed_classes_info[0]['id_str']] 
            self.log(f"Single class detected. Using ID '{yaml_names[0]}' for YAML label.")
        else:
            yaml_names = ['object']
            self.log(f"Merging {len(allowed_classes_info)} classes to 'object'.")

        yaml_path = self._create_detect_yaml(run_dir, dirs, yaml_names)
        self._run_yolo_detect(yaml_path, training_config, export_tflite)

    # --- OBJECT CLASSIFICATION ---
    def start_classification_training(self, folders, settings_store, min_samples, training_config, export_tflite=False):
        self.log("--- Initializing Classification Mode (Crop & Train) ---")
        
        session_name = f"run_classify_{random.randint(1000, 9999)}"
        run_dir = os.path.join(os.getcwd(), "runs", session_name)
        self.log(f"Session Directory: {run_dir}")

        allowed_classes_info = self._get_allowed_classes_info(folders, settings_store, min_samples)
        allowed_map = {info['name']: info['id_str'] for info in allowed_classes_info}
        
        if not allowed_map:
            self.log("Error: No classes meet the minimum sample criteria.")
            return
        
        # 1. Create Folders
        dirs = {
            'train': os.path.join(run_dir, "train"),
            'val': os.path.join(run_dir, "val")
        }
        for split in ['train', 'val']:
            for id_str in allowed_map.values():
                os.makedirs(os.path.join(dirs[split], id_str), exist_ok=True)

        # 2. Process & Crop
        total_crops = self._process_classification_dataset(folders, dirs, settings_store, allowed_map)
        
        # 3. Cleanup Empty Folders
        self.log("Cleaning up empty category folders...")
        for split in ['train', 'val']:
            split_path = dirs[split]
            if os.path.exists(split_path):
                for cls_folder in os.listdir(split_path):
                    full_p = os.path.join(split_path, cls_folder)
                    if os.path.isdir(full_p):
                        if not os.listdir(full_p): # Check if empty
                            os.rmdir(full_p)
                            self.log(f"Removed empty folder: {cls_folder} ({split})")

        self.log(f"Cropping Complete. Total Valid Crops: {total_crops}")
        
        if total_crops == 0:
            self.log("Error: No objects were successfully cropped.")
            return

        self._run_yolo_classify(run_dir, training_config, export_tflite)

    # --- HELPERS ---

    def _create_detect_dir_structure(self, run_dir):
        dirs = {
            'train_imgs': os.path.join(run_dir, "train", "images"),
            'train_lbls': os.path.join(run_dir, "train", "labels"),
            'val_imgs': os.path.join(run_dir, "val", "images"),
            'val_lbls': os.path.join(run_dir, "val", "labels")
        }
        for d in dirs.values(): os.makedirs(d, exist_ok=True)
        return dirs

    def _get_allowed_classes_info(self, folders, settings_store, min_limit):
        """Returns list of dicts: [{'name': 'cat', 'id_str': '1'}, ...]"""
        class_counts = {} 
        class_id_map = {} 

        for folder in folders:
            local_map = self._load_notes_json(folder)
            labels_dir = os.path.join(folder, "labels")
            if not os.path.exists(labels_dir): continue

            for filename in os.listdir(labels_dir):
                if not filename.endswith(".txt"): continue
                try:
                    with open(os.path.join(labels_dir, filename), 'r') as f:
                        for line in f:
                            parts = line.strip().split()
                            if parts:
                                cid = int(parts[0])
                                info = local_map.get(cid)
                                if info:
                                    cname = info['name']
                                    class_id_map[cname] = info['id_str']
                                    
                                    key = f"{cname}::{folder}"
                                    usage_pct = settings_store.get(key, {}).get('usage', 100.0)
                                    
                                    current = class_counts.get(cname, 0)
                                    class_counts[cname] = current + (usage_pct / 100.0)
                except: pass
        
        result = []
        for cname, count in class_counts.items():
            if count >= min_limit:
                result.append({'name': cname, 'id_str': class_id_map[cname]})
        return result

    def _process_detect_dataset(self, folders, dirs, settings_store, allowed_names_set, single_class_mode=False):
        processed_count = 0
        for folder in folders:
            self.log(f"Processing: {os.path.basename(folder)}")
            local_map = self._load_notes_json(folder)
            
            img_dir = os.path.join(folder, "images")
            lbl_dir = os.path.join(folder, "labels")
            if not os.path.exists(img_dir) or not os.path.exists(lbl_dir): continue

            images = [f for f in os.listdir(img_dir) if f.lower().endswith(('.jpg','.png','.jpeg'))]
            
            for img_file in images:
                lbl_file = os.path.splitext(img_file)[0] + ".txt"
                lbl_path = os.path.join(lbl_dir, lbl_file)
                if not os.path.exists(lbl_path): continue

                valid_objects = []
                with open(lbl_path, 'r') as f:
                    for line in f:
                        parts = line.strip().split()
                        if not parts: continue
                        try:
                            cid = int(parts[0])
                            info = local_map.get(cid)
                            if not info: continue
                            
                            cname = info['name']
                            if cname not in allowed_names_set: continue

                            key = f"{cname}::{folder}"
                            usage = settings_store.get(key, {}).get('usage', 100.0)
                            split = settings_store.get(key, {}).get('split', 70.0)

                            if random.uniform(0, 100) <= usage:
                                new_id = 0 # Single Class Force ID 0
                                new_line = f"{new_id} {' '.join(parts[1:])}\n"
                                valid_objects.append((new_line, split))
                        except: pass

                if valid_objects:
                    processed_count += 1
                    avg_split = sum([x[1] for x in valid_objects]) / len(valid_objects)
                    is_train = random.uniform(0, 100) <= avg_split

                    target_img_dir = dirs['train_imgs'] if is_train else dirs['val_imgs']
                    target_lbl_dir = dirs['train_lbls'] if is_train else dirs['val_lbls']

                    shutil.copy(os.path.join(img_dir, img_file), os.path.join(target_img_dir, img_file))
                    with open(os.path.join(target_lbl_dir, lbl_file), 'w') as f_out:
                        for obj_line, _ in valid_objects:
                            f_out.write(obj_line)
        return processed_count

    def _process_classification_dataset(self, folders, dirs, settings_store, allowed_map):
        total_crops = 0
        
        for folder in folders:
            self.log(f"Scanning for crops in: {os.path.basename(folder)}")
            local_map = self._load_notes_json(folder)
            
            img_dir = os.path.join(folder, "images")
            lbl_dir = os.path.join(folder, "labels")
            
            if not os.path.exists(img_dir) or not os.path.exists(lbl_dir): continue

            images = [f for f in os.listdir(img_dir) if f.lower().endswith(('.jpg','.png','.jpeg'))]
            
            for img_file in images:
                lbl_file = os.path.splitext(img_file)[0] + ".txt"
                lbl_path = os.path.join(lbl_dir, lbl_file)
                if not os.path.exists(lbl_path): continue

                img_path = os.path.join(img_dir, img_file)
                img_cv = cv2.imread(img_path)
                if img_cv is None: continue
                
                h_img, w_img, _ = img_cv.shape

                with open(lbl_path, 'r') as f:
                    obj_idx = 0
                    for line in f:
                        parts = line.strip().split()
                        if not parts: continue
                        try:
                            cid = int(parts[0])
                            info = local_map.get(cid)
                            if not info: continue

                            cname = info['name']
                            if cname not in allowed_map: continue
                            
                            target_id_str = allowed_map[cname]

                            key = f"{cname}::{folder}"
                            usage = settings_store.get(key, {}).get('usage', 100.0)
                            split = settings_store.get(key, {}).get('split', 70.0)

                            if random.uniform(0, 100) <= usage:
                                x_center, y_center = float(parts[1]), float(parts[2])
                                width, height = float(parts[3]), float(parts[4])

                                x1 = int((x_center - width / 2) * w_img)
                                y1 = int((y_center - height / 2) * h_img)
                                x2 = int((x_center + width / 2) * w_img)
                                y2 = int((y_center + height / 2) * h_img)

                                x1, y1 = max(0, x1), max(0, y1)
                                x2, y2 = min(w_img, x2), min(h_img, y2)

                                crop = img_cv[y1:y2, x1:x2]
                                if crop.size == 0 or crop.shape[0] == 0 or crop.shape[1] == 0: continue

                                is_train = random.uniform(0, 100) <= split
                                split_folder = dirs['train'] if is_train else dirs['val']
                                
                                save_folder = os.path.join(split_folder, target_id_str)
                                if not os.path.exists(save_folder):
                                    os.makedirs(save_folder, exist_ok=True)
                                
                                save_name = f"{os.path.splitext(img_file)[0]}_crop_{obj_idx}.jpg"
                                save_path = os.path.join(save_folder, save_name)
                                if cv2.imwrite(save_path, crop):
                                    total_crops += 1
                                    obj_idx += 1
                        except Exception:
                            pass

        return total_crops

    def _create_detect_yaml(self, run_dir, dirs, names):
        yaml_path = os.path.join(run_dir, "data.yaml")
        yaml_data = {
            'path': os.path.abspath(run_dir),
            'train': os.path.abspath(dirs['train_imgs']),
            'val': os.path.abspath(dirs['val_imgs']),
            'names': names
        }
        with open(yaml_path, 'w') as f:
            yaml.dump(yaml_data, f, sort_keys=False)
        return yaml_path

    def _run_yolo_detect(self, yaml_path, config, export_tflite):
        self._run_yolo_generic(config['model_path'], yaml_path, config, export_tflite)

    def _run_yolo_classify(self, data_path, config, export_tflite):
        self._run_yolo_generic(config['model_path'], data_path, config, export_tflite)

    def _run_yolo_generic(self, model_source, data_source, config, export_tflite):
        self.log(f"Loading Model: {model_source}")
        try:
            model = YOLO(model_source)
            args = {
                'data': data_source,
                'epochs': config['epochs'],
                'batch': config['batch'],
                'imgsz': config['imgsz'],
                'patience': config['patience'],
                'optimizer': config['optimizer'],
                'lr0': config['lr0'],
                'workers': config.get('workers', 8),
                'cache': config.get('cache', True)
            }
            self.log("Starting Training...")
            results = model.train(**args)
            self.log("Training Finished Successfully.")
            
            # --- TFLite Export Logic ---
            if export_tflite:
                self.log("Exporting best model to TFLite format...")
                try:
                    # model.export() usually picks up the best.pt from the recent train run automatically
                    model.export(format='tflite') 
                    self.log("TFLite Export Complete.")
                except Exception as ex:
                    self.log(f"Export Failed: {ex}")

        except Exception as e:
            self.log(f"CRITICAL ERROR: {e}")
            raise e

    def _load_notes_json(self, folder):
        notes_path = os.path.join(folder, "notes.json")
        result = {}
        if os.path.exists(notes_path):
            try:
                with open(notes_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for c in data.get("categories", []):
                        result[c['id']] = {
                            'name': c['name'],
                            'id_str': str(c['id'])
                        }
            except: pass
        return result