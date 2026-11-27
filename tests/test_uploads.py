import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from images import GIF, JPEG, PDF, SVG, WEBP, png_bytes, storage  # noqa: E402
from uploads import detect_mime, limits, safe_filename, validate_images  # noqa: E402


class UploadValidationTest(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("BCP_MAX_IMAGE_MB", None)

    def test_u1_valid_formats_detected_by_signature(self):
        images, errors = validate_images([
            storage(png_bytes(), "a.png"), storage(JPEG, "b.jpg", "image/jpeg"), storage(WEBP, "c.webp", "image/webp"),
        ])
        self.assertEqual(errors, [])
        self.assertEqual([image["mime"] for image in images], ["image/png", "image/jpeg", "image/webp"])
        self.assertEqual([image["index"] for image in images], [1, 2, 3])

    def test_u2_unsupported_formats_rejected(self):
        for data, name in ((GIF, "x.gif"), (SVG, "x.svg"), (PDF, "x.pdf"), (b"apenas texto", "x.txt")):
            with self.subTest(name=name):
                images, errors = validate_images([storage(data, name)])
                self.assertEqual(images, [])
                self.assertIn("formato não aceito", errors[0]["reason"])

    def test_u3_renamed_text_file_rejected(self):
        images, errors = validate_images([storage(b"isto nao e uma imagem", "tela.png", "image/png")])
        self.assertEqual(images, [])
        self.assertEqual(errors[0]["name"], "tela.png")

    def test_u4_extension_does_not_decide_mime(self):
        images, _ = validate_images([storage(png_bytes(), "tela.jpg", "image/jpeg")])
        self.assertEqual(images[0]["mime"], "image/png")

    def test_u5_empty_file_rejected(self):
        images, errors = validate_images([storage(b"", "vazio.png")])
        self.assertEqual(images, [])
        self.assertIn("vazio", errors[0]["reason"])

    def test_u6_file_above_limit_rejected(self):
        big = png_bytes() + b"\x00" * (limits()["max_image_bytes"])
        images, errors = validate_images([storage(big, "grande.png")])
        self.assertEqual(images, [])
        self.assertIn("5 MB", errors[0]["reason"])

    def test_u7_seventh_image_rejects_request(self):
        files = [storage(png_bytes(), f"t{i}.png") for i in range(7)]
        images, errors = validate_images(files)
        self.assertEqual(images, [])
        self.assertIn("no máximo 6", errors[0]["reason"])

    def test_six_images_accepted(self):
        images, errors = validate_images([storage(png_bytes(), f"t{i}.png") for i in range(6)])
        self.assertEqual(errors, [])
        self.assertEqual(len(images), 6)

    def test_u8_limit_is_configurable(self):
        os.environ["BCP_MAX_IMAGE_MB"] = "0.5"
        data = png_bytes() + b"\x00" * (600 * 1024)
        images, errors = validate_images([storage(data, "a.png")])
        self.assertEqual(images, [])
        self.assertIn("0,5 MB", errors[0]["reason"])

    def test_one_bad_file_invalidates_all(self):
        images, errors = validate_images([storage(png_bytes(), "ok.png"), storage(GIF, "ruim.gif")])
        self.assertEqual(images, [])
        self.assertEqual([error["name"] for error in errors], ["ruim.gif"])

    def test_u10_filename_without_path(self):
        self.assertEqual(safe_filename("../../etc/x.png"), "x.png")
        self.assertEqual(safe_filename("C:\\fotos\\tela 1.png"), "tela 1.png")
        self.assertEqual(safe_filename("a\x00b.png"), "ab.png")
        self.assertEqual(safe_filename(""), "imagem")

    def test_detect_mime_unknown(self):
        self.assertIsNone(detect_mime(b""))
        self.assertIsNone(detect_mime(b"RIFF\x00\x00\x00\x00WAVE"))


if __name__ == "__main__":
    unittest.main()
