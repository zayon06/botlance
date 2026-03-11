import sys
import base64
import requests
import os
from config import OLLAMA_HOST, OLLAMA_MODEL

def test_ollama_captcha(image_path: str):
    """
    Sends a sample CAPTCHA image to the local Ollama instance to test if it's working.
    """
    if not os.path.exists(image_path):
        print(f"Error: Could not find image at {image_path}")
        return False
        
    print(f"Testing Ollama connection at {OLLAMA_HOST} with model {OLLAMA_MODEL}...")
    
    try:
        with open(image_path, "rb") as f:
            img_bytes = f.read()
            
        import cv2
        import numpy as np
        
        # Convert bytes to cv2 image format
        nparr = np.frombuffer(img_bytes, np.uint8)
        img_cv = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        # Reshape the image to be a list of pixels
        pixels = img_cv.reshape((-1, 3))
        pixels = np.float32(pixels)
        
        # Define criteria and apply kmeans()
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
        k = 2
        _, labels, centers = cv2.kmeans(pixels, k, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
        
        # Find the most common label
        counts = np.bincount(labels.flatten())
        bg_label = np.argmax(counts)
        
        mask = labels.reshape(img_cv.shape[:2])
        binary = np.full(img_cv.shape[:2], 255, dtype=np.uint8)
        binary[mask != bg_label] = 0
        
        # Save a debug copy to visualize what we are sending
        cv2.imwrite("screenshots/test_kmeans_debug.png", binary)
        print("Saved preprocessed test image to screenshots/test_kmeans_debug.png")
        
        success, encoded_img = cv2.imencode('.png', binary)
        img_bytes = encoded_img.tobytes()
        
        img_base64 = base64.b64encode(img_bytes).decode('utf-8')
        
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": "Read the math equation in this image and calculate the result. First write out the equation you see, then write the final answer. E.g. 2 + 5 = 7",
            "images": [img_base64],
            "stream": False,
            "options": {
                "temperature": 0.0
            }
        }
        
        response = requests.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=120)
        
        if response.status_code == 200:
            result_text = response.json().get("response", "").strip()
            print(f"\nOllama Raw Response: '{result_text}'")
            
            # Simple fallback check for tests
            import re
            cleaned_text = result_text.replace('$', '').replace('=', '')
            cleaned_text = re.sub(r'\\[a-zA-Z]+\{([^}]*)\}', r'\1', cleaned_text)
            cleaned_text = cleaned_text.replace(r'\times', '*').replace('x', '*').replace('X', '*')
            
            print(f"Cleaned Text: {cleaned_text}")
            
            match = re.search(r'(\d+)\s*([\+\-\*])\s*(\d+)', cleaned_text)
            if match:
                num1 = int(match.group(1))
                operator = match.group(2)
                num2 = int(match.group(3))
                result = 0
                if operator == '+': result = num1 + num2
                elif operator == '-': result = num1 - num2
                elif operator == '*': result = num1 * num2
                print(f"Explicitly Parsed Equation: {num1} {operator} {num2} = {result}")
            else:
                # If there's just a number, it's just the answer
                nums = re.findall(r'\d+', cleaned_text)
                if nums:
                    print(f"Fallback digit parsed: {nums[-1]}")
            return True
        else:
            print(f"FAILED! Status code: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("\n" + "="*50)
        print("CONNECTION ERROR: Could not connect to Ollama.")
        print(f"Is Ollama running locally at {OLLAMA_HOST}?")
        print("="*50 + "\n")
        return False
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return False

if __name__ == "__main__":
    test_image = "screenshots/last_captcha_gemini.png"
    if len(sys.argv) > 1:
        test_image = sys.argv[1]
        
    if os.path.exists(test_image):
        print(f"Found test image: {test_image}")
        test_ollama_captcha(test_image)
    else:
        print(f"Could not find a default test image at {test_image}.")
        print("Usage: python test_ollama_captcha.py [path_to_captcha_image.png]")
