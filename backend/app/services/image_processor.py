"""Image preprocessing service.

Handles deskewing, denoising, contrast enhancement, binarization, and cropping.
"""

import cv2
import numpy as np
from pathlib import Path
from typing import Tuple, Optional
import fitz  # PyMuPDF

from ..core.config import settings


class ImagePreprocessor:
    """Handles all image preprocessing steps."""
    
    def __init__(self):
        self.logs: list[str] = []
    
    def log(self, message: str) -> None:
        """Add a log message."""
        self.logs.append(message)
    
    def load_image(self, path: Path) -> np.ndarray:
        """Load image from file path."""
        ext = path.suffix.lower()
        
        if ext == ".pdf":
            return self._load_pdf(path)
        else:
            img = cv2.imread(str(path))
            if img is None:
                raise ValueError(f"Could not load image: {path}")
            return img
    
    def _load_pdf(self, path: Path) -> np.ndarray:
        """Load first page of PDF as image."""
        doc = fitz.open(str(path))
        page = doc[0]
        
        # Render at 300 DPI
        mat = fitz.Matrix(300/72, 300/72)
        pix = page.get_pixmap(matrix=mat)
        
        # Convert to numpy array
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
            pix.height, pix.width, pix.n
        )
        
        # Convert RGB to BGR for OpenCV
        if pix.n == 4:  # RGBA
            img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
        elif pix.n == 3:  # RGB
            img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        
        doc.close()
        return img
    
    def detect_input_type(self, path: Path) -> str:
        """Detect if input is raster image, vector PDF, or scanned PDF."""
        ext = path.suffix.lower()
        
        if ext in [".jpg", ".jpeg", ".png"]:
            return "raster_image"
        
        if ext == ".pdf":
            return self._classify_pdf(path)
        
        return "unknown"
    
    def _classify_pdf(self, path: Path) -> str:
        """Classify PDF as vector or scanned."""
        doc = fitz.open(str(path))
        page = doc[0]
        
        # Check for vector content
        drawings = page.get_drawings()
        text = page.get_text()
        
        # Check for images
        images = page.get_images()
        
        doc.close()
        
        # If has drawings/text and no large images -> vector
        if (len(drawings) > 10 or len(text) > 100) and len(images) == 0:
            return "vector_pdf"
        
        # If has large images -> scanned
        if len(images) > 0:
            return "scanned_pdf"
        
        return "vector_pdf"
    
    def preprocess(self, image: np.ndarray) -> np.ndarray:
        """Run full accuracy-focused preprocessing pipeline."""
        self.log("Starting accuracy-first preprocessing pipeline...")
        
        # Convert to grayscale
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            self.log("Converted to grayscale (8-bit)")
        else:
            gray = image.copy()
        
        # Step 1: Denoise with Median Blur
        # Median blur is better for removing salt-and-pepper noise common in scans
        denoised = cv2.medianBlur(gray, 3)
        self.log("Applied median denoising")
        
        # Step 2: Deskew (detect rotation and rotate)
        deskewed = self.deskew(denoised)
        self.log("Geometric deskewing completed")
        
        # Step 3: Adaptive Thresholding
        # Adaptive is better than Otsu for varied lighting/scan quality
        binary = cv2.adaptiveThreshold(
            deskewed, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            15, 8
        )
        self.log("Applied adaptive Gaussian thresholding")
        
        # Step 4: Correct Perspective (Optional/Placeholder)
        # If strong skew is detected, we could perform 4-point transform here
        corrected = self.correct_perspective(binary)
        
        # Step 5: Crop whitespace
        cropped = self.crop_whitespace(corrected)
        self.log("Removed peripheral whitespace")
        
        return cropped
    
    def correct_perspective(self, image: np.ndarray) -> np.ndarray:
        """Placeholder for perspective correction."""
        # For now just return as is, or implement simple check
        return image
    
    def deskew(self, image: np.ndarray, max_angle: float = 10.0) -> np.ndarray:
        """Deskew image using Hough line detection."""
        # Detect edges
        edges = cv2.Canny(image, 50, 150, apertureSize=3)
        
        # Detect lines using HoughLines
        lines = cv2.HoughLines(edges, 1, np.pi / 180, 200)
        
        if lines is None:
            return image
        
        # Calculate angles
        angles = []
        for line in lines:
            rho, theta = line[0]
            angle = (theta * 180 / np.pi) - 90
            if abs(angle) < max_angle:
                angles.append(angle)
        
        if not angles:
            return image
        
        # Use median angle for robustness
        median_angle = np.median(angles)
        
        if abs(median_angle) < 0.1:
            return image
        
        # Rotate image
        (h, w) = image.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
        rotated = cv2.warpAffine(
            image, M, (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE
        )
        
        self.log(f"Deskewed by {median_angle:.2f} degrees")
        return rotated
    
    def denoise(self, image: np.ndarray) -> np.ndarray:
        """Remove noise using bilateral filter."""
        # Bilateral filter preserves edges while smoothing
        denoised = cv2.bilateralFilter(image, 9, 75, 75)
        return denoised
    
    def enhance_contrast(self, image: np.ndarray) -> np.ndarray:
        """Enhance contrast using adaptive histogram equalization."""
        # CLAHE (Contrast Limited Adaptive Histogram Equalization)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(image)
        return enhanced
    
    def binarize(self, image: np.ndarray) -> np.ndarray:
        """Binarize image using Otsu's method with adaptive thresholding."""
        # Try Otsu's method first
        _, binary = cv2.threshold(
            image, 0, 255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )
        
        # Also apply adaptive thresholding for comparison
        adaptive = cv2.adaptiveThreshold(
            image, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            11, 2
        )
        
        # Use Otsu's result (generally better for floor plans)
        return binary
    
    def crop_whitespace(self, image: np.ndarray, padding: int = 20) -> np.ndarray:
        """Crop whitespace from image borders."""
        # Invert if needed (assume white background)
        if np.mean(image) > 127:
            inverted = 255 - image
        else:
            inverted = image
        
        # Find non-zero pixels
        coords = cv2.findNonZero(inverted)
        
        if coords is None:
            return image
        
        # Get bounding rectangle
        x, y, w, h = cv2.boundingRect(coords)
        
        # Add padding
        x = max(0, x - padding)
        y = max(0, y - padding)
        w = min(image.shape[1] - x, w + 2 * padding)
        h = min(image.shape[0] - y, h + 2 * padding)
        
        # Crop original image (not inverted)
        cropped = image[y:y+h, x:x+w]
        
        return cropped
    
    def save_image(self, image: np.ndarray, path: Path) -> None:
        """Save image to file."""
        cv2.imwrite(str(path), image)
        self.log(f"Saved preprocessed image to {path}")
    
    def create_preview(
        self,
        image: np.ndarray,
        path: Path,
        max_size: int = 1200
    ) -> Tuple[int, int]:
        """Create a preview image scaled to max_size."""
        h, w = image.shape[:2]
        
        # Calculate scale factor
        scale = min(max_size / w, max_size / h, 1.0)
        
        if scale < 1.0:
            new_w = int(w * scale)
            new_h = int(h * scale)
            preview = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
        else:
            preview = image
            new_w, new_h = w, h
        
        # Convert to RGB for preview if grayscale
        if len(preview.shape) == 2:
            preview = cv2.cvtColor(preview, cv2.COLOR_GRAY2BGR)
        
        cv2.imwrite(str(path), preview)
        return new_w, new_h


def preprocess_image(input_path: Path, output_path: Path, preview_path: Path) -> dict:
    """Main preprocessing function."""
    processor = ImagePreprocessor()
    
    # Detect input type
    input_type = processor.detect_input_type(input_path)
    
    # Load image
    image = processor.load_image(input_path)
    original_size = image.shape[:2]
    
    # Preprocess
    processed = processor.preprocess(image)
    
    # Save preprocessed image
    processor.save_image(processed, output_path)
    
    # Create preview
    preview_size = processor.create_preview(processed, preview_path)
    
    return {
        "input_type": input_type,
        "original_size": original_size,
        "processed_size": processed.shape[:2],
        "preview_size": preview_size,
        "logs": processor.logs,
    }
