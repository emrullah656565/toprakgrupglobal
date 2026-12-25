"""Print-only improvement of a photographed blue company stamp.

The stored original is never changed. Detect a compact blue-ink area, retain
the actual pixels in that area, and correct the paper's white balance. If the
ink cannot be reliably located (including non-blue marks), show the original.
"""
from io import BytesIO
from PIL import Image, ImageChops, ImageFilter, ImageOps, UnidentifiedImageError


def _percentile(channel, fraction):
    hist = channel.histogram()
    cutoff = channel.width * channel.height * fraction
    total = 0
    for value, count in enumerate(hist):
        total += count
        if total >= cutoff:
            return value
    return 255


def print_stamp(raw):
    if not raw:
        return raw
    try:
        with Image.open(BytesIO(raw)) as source:
            if source.width * source.height > 4_000_000 or max(source.size) > 2000:
                return raw
            # Composite transparent uploads on paper without changing ink.
            rgba = source.convert("RGBA")
            rgb = Image.new("RGB", rgba.size, "white")
            rgb.paste(rgba, mask=rgba.getchannel("A"))
        probe = rgb.copy()
        probe.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
        r, g, b = probe.split()
        # Blue ink must be measurably bluer than both red and green.
        blue = ImageChops.darker(
            ImageChops.subtract(b, r).point(lambda v: 255 if v >= 14 else 0),
            ImageChops.subtract(b, g).point(lambda v: 255 if v >= 5 else 0),
        ).filter(ImageFilter.MedianFilter(3))
        bbox = blue.getbbox()
        if not bbox:
            return raw
        x0, y0, x1, y1 = bbox
        bw, bh = x1-x0, y1-y0
        ink_count = blue.histogram()[255]
        if (bw < 40 or bh < 12 or bw < bh*1.4 or ink_count < 80
                or ink_count < bw*bh*.015 or bw*bh > probe.width*probe.height*.8):
            return raw
        # Keep a generous margin around detected ink; no letters are redrawn.
        pad = max(5, round(max(bw, bh)*.045))
        sx, sy = rgb.width/probe.width, rgb.height/probe.height
        crop = rgb.crop((max(0, int((x0-pad)*sx)), max(0, int((y0-pad)*sy)),
                         min(rgb.width, int((x1+pad)*sx+.99)),
                         min(rgb.height, int((y1+pad)*sy+.99))))
        channels = crop.split()
        whites = [_percentile(c, .70) for c in channels]
        if min(whites) < 90:  # No reliable light paper reference.
            return raw
        # Correct the paper tint without painting or reconstructing ink.
        balanced = Image.merge("RGB", tuple(
            c.point([min(255, round(v*255/max(1, white*.96))) for v in range(256)])
            for c, white in zip(channels, whites)
        ))
        out = BytesIO()
        balanced.save(out, "PNG", optimize=True)
        return out.getvalue() if out.tell() <= 2*1024*1024 else raw
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return raw


def fit_print_mark(raw):
    """Trim surrounding near-white canvas for layout only; retain original ink."""
    if not raw:
        return raw
    try:
        with Image.open(BytesIO(raw)) as source:
            if source.width * source.height > 4_000_000 or max(source.size) > 2000:
                return raw
            rgba = source.convert("RGBA")
            rgb = Image.new("RGB", rgba.size, "white")
            rgb.paste(rgba, mask=rgba.getchannel("A"))
        # Locate all visible color, not just blue; leave generous margin.
        diff = ImageChops.difference(rgb, Image.new("RGB",rgb.size,"white"))
        r,g,b=diff.split()
        bbox=ImageChops.lighter(ImageChops.lighter(r,g),b).point(
            lambda v:255 if v>=24 else 0).getbbox()
        if not bbox:
            return raw
        x0,y0,x1,y1=bbox
        pad=max(8,round(max(x1-x0,y1-y0)*.035))
        crop=rgb.crop((max(0,x0-pad),max(0,y0-pad),min(rgb.width,x1+pad),min(rgb.height,y1+pad)))
        if crop.size==rgb.size:
            return raw
        out=BytesIO()
        crop.save(out,"PNG",optimize=True)
        return out.getvalue() if out.tell() <= 2*1024*1024 else raw
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):
        return raw
