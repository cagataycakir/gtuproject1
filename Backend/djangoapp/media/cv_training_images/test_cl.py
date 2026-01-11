import cv2
import json
import numpy as np
import tkinter as tk
from tkinter import filedialog, messagebox
from ultralytics import YOLO
import os

def load_label_map(json_path):
    """
    Parses notes.json to map the string IDs used in folder names 
    back to human readable names.
    """
    id_to_name = {}
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            # categories usually looks like: [{"id": 1, "name": "cat"}, ...]
            for c in data.get("categories", []):
                # We map the STRING version of the ID to the Name
                # because YOLO Classification uses folder names (which are IDs) as class names
                id_to_name[str(c['id'])] = c['name']
    except Exception as e:
        print(f"Error loading JSON: {e}")
    return id_to_name

def main():
    # 1. Setup UI for file selection
    root = tk.Tk()
    root.withdraw() # Hide main window

    print("--- STEP 1: Select Model ---")
    model_path = filedialog.askopenfilename(
        title="Select Model (.pt or .tflite)",
        filetypes=[("Model Files", "*.pt *.tflite")]
    )
    if not model_path: return

    print("--- STEP 2: Select Notes JSON ---")
    json_path = filedialog.askopenfilename(
        title="Select notes.json (Label Map)",
        filetypes=[("JSON Files", "*.json")]
    )
    if not json_path: return

    print("--- STEP 3: Select Image ---")
    img_path = filedialog.askopenfilename(
        title="Select Image to Test",
        filetypes=[("Images", "*.jpg *.jpeg *.png *.bmp *.webp")]
    )
    if not img_path: return

    # 2. Load Resources
    print(f"Loading model: {os.path.basename(model_path)}...")
    try:
        model = YOLO(model_path)
    except Exception as e:
        messagebox.showerror("Error", f"Failed to load model: {e}")
        return

    label_map = load_label_map(json_path)
    print(f"Loaded {len(label_map)} labels from JSON.")

    # 3. Read Image
    original_img = cv2.imread(img_path)
    if original_img is None:
        print("Error: Could not read image.")
        return

    # Resize for screen if too huge
    screen_h = root.winfo_screenheight() - 100
    h, w = original_img.shape[:2]
    scale = 1.0
    if h > screen_h:
        scale = screen_h / h
        original_img = cv2.resize(original_img, (int(w*scale), int(h*scale)))

    print("\nControls:")
    print("  1. Draw a box with mouse to select a region.")
    print("  2. Press SPACE or ENTER to confirm selection.")
    print("  3. Press 'c' to cancel selection (and exit loop).")
    print("  4. Press 'q' or ESC to quit completely.")

    while True:
        # 4. Region Selection (ROI)
        # selectROI allows you to draw a rectangle. 
        # Returns (x, y, w, h)
        bbox = cv2.selectROI("Select Region (Space to confirm, C to cancel)", original_img, showCrosshair=True, fromCenter=False)
        
        # If width or height is 0, user cancelled selection
        if bbox[2] == 0 or bbox[3] == 0:
            print("Selection cancelled.")
            break

        x, y, w, h = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
        
        # Crop the image
        cropped_region = original_img[y:y+h, x:x+w]

        if cropped_region.size == 0:
            print("Empty crop, try again.")
            continue

        # 5. Run Inference
        # We perform classification on the cropped chunk
        results = model.predict(cropped_region, verbose=False)
        
        # 6. Interpret Results
        # For classification, we look at probs
        try:
            top_result = results[0].probs
            top_class_index = int(top_result.top1)
            confidence = float(top_result.top1conf)
            
            # Get the folder name YOLO used (e.g., "5")
            model_class_name = results[0].names[top_class_index]
            
            # Map "5" -> "Cat" using our JSON map
            human_name = label_map.get(model_class_name, f"Unknown ID ({model_class_name})")

            # 7. Show Result
            print(f"\n>>> RESULT: {human_name} (ID: {model_class_name})")
            print(f">>> Confidence: {confidence:.2%}")

            # Display crop with label
            result_display = cropped_region.copy()
            
            # Add text background for readability
            text = f"{human_name}: {confidence:.1%}"
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
            cv2.rectangle(result_display, (0, 0), (tw + 10, th + 10), (0, 0, 0), -1)
            cv2.putText(result_display, text, (5, th + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            
            cv2.imshow("Prediction Result (Press Key to Continue)", result_display)
            cv2.waitKey(0)
            cv2.destroyWindow("Prediction Result (Press Key to Continue)")

        except Exception as e:
            print(f"Processing error: {e}")
            print("Make sure you are using a CLASSIFICATION model (yolo-cls), not detection.")

        # Ask to continue
        cv2.destroyWindow("Select Region (Space to confirm, C to cancel)")
        
        # Re-open original to select again (workaround for selectROI closing)
        # In a robust app we'd handle window instances better, but this loops fine for testing.

    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()