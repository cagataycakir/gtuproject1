import tkinter as tk
from tkinter import filedialog
from ultralytics import YOLO
import cv2
import numpy as np

def run_test():
    # 1. Initialize Tkinter to get screen size
    root = tk.Tk()
    root.withdraw() # Hide the main window

    # Get screen dimensions
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()

    # 2. Select Model
    print("Select your model file (best.pt)...")
    model_path = filedialog.askopenfilename(
        title="Select Model File",
        filetypes=[("PyTorch Model", "*.pt")]
    )
    if not model_path: return

    # 3. Select Image
    print("Select an image...")
    image_path = filedialog.askopenfilename(
        title="Select Image",
        filetypes=[("Images", "*.jpg *.jpeg *.png *.bmp *.webp")]
    )
    if not image_path: return

    # 4. Run Prediction
    try:
        model = YOLO(model_path)
        
        # Run inference
        results = model.predict(source=image_path, conf=0.3)

        for r in results:
            # Get the image with boxes drawn
            im_array = r.plot() 
            
            # --- RESIZING LOGIC ---
            h, w = im_array.shape[:2]
            
            # Calculate max allowed size (90% of screen to leave room for borders)
            max_w = int(screen_width * 0.9)
            max_h = int(screen_height * 0.9)
            
            # Calculate scale factor to fit within screen
            scale = min(max_w / w, max_h / h)
            
            # Only resize if the image is larger than the screen
            if scale < 1.0:
                new_w = int(w * scale)
                new_h = int(h * scale)
                im_array = cv2.resize(im_array, (new_w, new_h))
            # ----------------------

            # Show using OpenCV
            cv2.imshow("YOLO Detection Results", im_array)
            
            print("Press any key on the image window to close...")
            
            # Keep window open loop
            while True:
                key = cv2.waitKey(100) 
                if key >= 0: break
                if cv2.getWindowProperty("YOLO Detection Results", cv2.WND_PROP_VISIBLE) < 1:
                    break

            cv2.destroyAllWindows()

    except Exception as e:
        print(f"Error: {e}")
        input("Press Enter to exit...")

if __name__ == "__main__":
    run_test()