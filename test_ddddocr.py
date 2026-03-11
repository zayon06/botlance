import traceback
try:
    import ddddocr
    try:
        ocr = ddddocr.DdddOcr(show_ad=False)
    except TypeError:
        ocr = ddddocr.DdddOcr()
    
    # Test if it works without crashing
    print("OCREngine successfully initialized:", type(ocr))
except Exception:
    traceback.print_exc()
