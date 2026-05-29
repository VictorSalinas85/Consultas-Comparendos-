"""
crear_icono.py — Genera simit.ico para la app SIMIT
Requiere: pip install pillow
Uso: python crear_icono.py
"""
from pathlib import Path

def crear_icono():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("[ERROR] Instala Pillow: pip install pillow")
        return

    DIR = Path(__file__).parent

    def dibujar(size):
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d   = ImageDraw.Draw(img)
        pad = size // 10

        # Fondo: círculo azul SIMIT
        d.ellipse([pad, pad, size - pad, size - pad],
                  fill="#1d6fde")

        # Letra S centrada
        font_size = int(size * 0.55)
        try:
            font = ImageFont.truetype("arialbd.ttf", font_size)
        except Exception:
            try:
                font = ImageFont.truetype("Arial Bold.ttf", font_size)
            except Exception:
                font = ImageFont.load_default()

        bbox  = d.textbbox((0, 0), "S", font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (size - tw) // 2 - bbox[0]
        y = (size - th) // 2 - bbox[1]
        # Sombra sutil
        d.text((x + 2, y + 2), "S", font=font, fill=(0, 0, 0, 80))
        d.text((x, y), "S", font=font, fill="white")
        return img

    # Generar todos los tamaños para el ICO
    sizes   = [16, 24, 32, 48, 64, 128, 256]
    imagenes = [dibujar(s) for s in sizes]

    ico_path = DIR / "simit.ico"
    imagenes[0].save(
        ico_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=imagenes[1:]
    )
    print(f"✔  Ícono creado: {ico_path}")

    # También guardar PNG de 256px por si se necesita
    png_path = DIR / "simit_icon.png"
    dibujar(256).save(png_path, format="PNG")
    print(f"✔  PNG creado  : {png_path}")


if __name__ == "__main__":
    crear_icono()
