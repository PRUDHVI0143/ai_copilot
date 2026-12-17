import io
from typing import List
from PIL import Image, ImageGrab

def capture_full_screen() -> Image.Image:
    """Captures the entire desktop screen with multi-monitor support and robust fallbacks."""
    try:
        return ImageGrab.grab(all_screens=True)
    except Exception:
        try:
            return ImageGrab.grab()
        except Exception as e:
            raise RuntimeError(f"Screen capture failed: {e}")

def capture_region(bbox) -> Image.Image:
    """Captures a specific bounding box (left, top, right, bottom)."""
    try:
        return ImageGrab.grab(bbox=bbox, all_screens=True)
    except Exception:
        try:
            return ImageGrab.grab(bbox=bbox)
        except Exception as e:
            raise RuntimeError(f"Region capture failed: {e}")

def stitch_images_vertically(images: List[Image.Image]) -> Image.Image:
    """Stitches multiple captured screenshots into a single seamless vertical image."""
    if not images:
        return None
    if len(images) == 1:
        return images[0]

    total_width = max(img.width for img in images)
    total_height = sum(img.height for img in images)

    stitched = Image.new("RGB", (total_width, total_height), color=(255, 255, 255))
    curr_y = 0
    for img in images:
        stitched.paste(img, (0, curr_y))
        curr_y += img.height

    return stitched
