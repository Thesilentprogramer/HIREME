"""Minimal 1x1 PNG placeholder — replace with real icons for release builds."""

from pathlib import Path
import struct
import zlib


def write_png(path: Path, size: int, rgb: tuple[int, int, int] = (16, 185, 129)) -> None:
    r, g, b = rgb
    raw = b"".join(b"\x00" + bytes([r, g, b]) * size for _ in range(size))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(
        b"IEND", b""
    )
    path.write_bytes(png)


def main() -> None:
    icons = Path(__file__).resolve().parent.parent / "src-tauri" / "icons"
    icons.mkdir(parents=True, exist_ok=True)
    write_png(icons / "32x32.png", 32)
    write_png(icons / "128x128.png", 128)
    write_png(icons / "128x128@2x.png", 256)
    # Tauri also wants .icns/.ico — copy PNG as stub; `tauri icon` regenerates later
    write_png(icons / "icon.png", 512)
    # Minimal empty stubs so config paths exist
    (icons / "icon.icns").write_bytes(b"")
    (icons / "icon.ico").write_bytes(b"")


if __name__ == "__main__":
    main()
