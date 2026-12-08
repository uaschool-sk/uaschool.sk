"""Import one image: apply EXIF rotation, scale, and drop all metadata.

The photos show children and some carry GPS coordinates, so nothing from
the original EXIF block may reach the repository. Needs Pillow.
"""

import os

from PIL import Image, ImageOps

MAX_EDGE = 2560


def import_image(src, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        if max(im.size) > MAX_EDGE:
            im.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
        icc = im.info.get("icc_profile")
        if dest.endswith(".png"):
            im.save(dest, "PNG", optimize=True)
        else:
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            im.save(dest, "JPEG", quality=85, optimize=True, progressive=True,
                    icc_profile=icc)


def has_metadata(path):
    with Image.open(path) as im:
        return bool(im.getexif()) or "exif" in im.info
