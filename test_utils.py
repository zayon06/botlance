import time
import re

from utils import speed_manager, random_delay

def test_speed_multiplier():
    print("--- Testing Global Speed Multiplier ---")
    
    print("\n1. Testing Default Speed (1.0x)")
    speed_manager.multiplier = 1.0
    start = time.time()
    random_delay(1.0, 1.0) # Should sleep exactly 1s
    end = time.time()
    print(f"Slept for {end - start:.2f}s (Expected ~1.0s)")
    
    print("\n2. Testing Fast Speed (0.5x)")
    speed_manager.multiplier = 0.5
    start = time.time()
    random_delay(1.0, 1.0) # Should sleep 0.5s
    end = time.time()
    print(f"Slept for {end - start:.2f}s (Expected ~0.5s)")
    
    print("\n3. Testing Slow Speed (2.0x)")
    speed_manager.multiplier = 2.0
    start = time.time()
    random_delay(1.0, 1.0) # Should sleep 2.0s
    end = time.time()
    print(f"Slept for {end - start:.2f}s (Expected ~2.0s)")

def test_captcha_regex():
    print("\n--- Testing CAPTCHA Regex Engine ---")
    
    test_cases = [
        "What is 15 + 3?",
        "Solve: 20 - 5",
        "10 * 2 =",
        "    4+ 4",
    ]
    
    for text in test_cases:
        match = re.search(r'(\d+)\s*([\+\-\*])\s*(\d+)', text)
        if match:
            num1 = int(match.group(1))
            op = match.group(2)
            num2 = int(match.group(3))
            
            res = 0
            if op == '+': res = num1 + num2
            elif op == '-': res = num1 - num2
            elif op == '*': res = num1 * num2
            
            print(f"SUCCESS: Parsed '{text}' -> {num1} {op} {num2} = {res}")
        else:
            print(f"FAILED: Could not parse '{text}'")

if __name__ == "__main__":
    test_speed_multiplier()
    test_captcha_regex()
    print("\nVerification checks complete.")
