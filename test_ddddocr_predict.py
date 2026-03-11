import traceback
from PIL import Image
import io

try:
    import ddddocr
    try:
        ocr = ddddocr.DdddOcr(show_ad=False)
    except TypeError:
        ocr = ddddocr.DdddOcr()
    
    print("OCREngine successfully initialized. Testing prediction...")
    
    # Create a dummy image
    img = Image.new('RGB', (60, 30), color = (73, 109, 137))
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='PNG')
    img_bytes = img_byte_arr.getvalue()
    
    # Try to predict
    res = ocr.classification(img_bytes)
    print("Prediction result:", res)
    
except Exception:
    traceback.print_exc()
