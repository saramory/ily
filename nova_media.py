"""In-memory personalized panel banner. No user image is written to disk."""
import io
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw

ROOT = Path(__file__).resolve().parent


def compose_banner(photo_bytes=None):
    with Image.open(ROOT / 'nova_banner.png') as source:
        banner = source.convert('RGB')
    with Image.open(ROOT / 'nova_mask.png') as source:
        mask = source.convert('L')
    box = mask.getbbox()
    size = (box[2] - box[0], box[3] - box[1])
    if photo_bytes:
        with Image.open(io.BytesIO(photo_bytes)) as source:
            avatar = ImageOps.fit(ImageOps.exif_transpose(source).convert('RGB'), size, method=Image.Resampling.LANCZOS)
    else:
        avatar = Image.new('RGB', size, '#152d27')
        draw = ImageDraw.Draw(avatar)
        w, h = size
        draw.ellipse((w*.35,h*.17,w*.65,h*.47),fill='#83b9a7')
        draw.ellipse((w*.18,h*.51,w*.82,h*1.1),fill='#83b9a7')
    banner.paste(avatar, box[:2], mask.crop(box))
    buffer = io.BytesIO()
    buffer.name = 'self-nova.jpg'
    banner.save(buffer, 'JPEG', quality=95)
    buffer.seek(0)
    return buffer


async def user_banner(client, user):
    try:
        photo = await client.download_profile_photo(user, file=bytes)
    except Exception:
        photo = None
    return compose_banner(photo)
