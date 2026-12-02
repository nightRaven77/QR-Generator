"""Pruebas unitarias para storage.py (preferencias, presets personalizados e historial)."""

import os
import tempfile
import unittest

import storage


class TestStudioStorage(unittest.TestCase):
    def test_settings_persist_and_recover_from_corrupt_json(self):
        with tempfile.TemporaryDirectory() as td:
            st = storage.StudioStorage(base_dir=td)
            defaults = st.load_settings()
            self.assertEqual(defaults["appearance_mode"], "Dark")

            st.save_settings(
                {
                    "appearance_mode": "Light",
                    "payload_type": "Wi-Fi",
                    "export_format": "SVG",
                    "target_resolution": "2400px",
                    "design": {"module_color": "#2563EB", "module_scale": 0.85},
                }
            )
            loaded = st.load_settings()
            self.assertEqual(loaded["appearance_mode"], "Light")
            self.assertEqual(loaded["payload_type"], "Wi-Fi")
            self.assertEqual(loaded["export_format"], "SVG")
            self.assertEqual(loaded["target_resolution"], "2400px")
            self.assertEqual(loaded["design"]["module_color"], "#2563EB")

            # Corromper archivo y validar recuperación segura
            with open(st.settings_path, "w", encoding="utf-8") as fh:
                fh.write("{json roto")
            recovered = st.load_settings()
            self.assertEqual(recovered["appearance_mode"], "Dark")

    def test_custom_presets_crud_and_protected_names(self):
        with tempfile.TemporaryDirectory() as td:
            st = storage.StudioStorage(base_dir=td)
            with self.assertRaises(ValueError):
                st.save_custom_preset("", {"module_color": "#111827"})
            with self.assertRaises(ValueError):
                st.save_custom_preset("nightraven", {"module_color": "#111827"}, protected_names={"NightRaven"})

            name = st.save_custom_preset("  Corporativo  ", {"module_color": "#2563EB"})
            self.assertEqual(name, "Corporativo")
            presets = st.list_custom_presets()
            self.assertIn("Corporativo", presets)
            self.assertEqual(presets["Corporativo"]["module_color"], "#2563EB")

            self.assertTrue(st.delete_custom_preset("Corporativo"))
            self.assertFalse(st.delete_custom_preset("Inexistente"))
            self.assertEqual(st.list_custom_presets(), {})

    def test_history_dedup_cap_search_delete_and_clear(self):
        with tempfile.TemporaryDirectory() as td:
            st = storage.StudioStorage(base_dir=td)

            # Deduplicación consecutiva idéntica
            st.add_history_entry("URL", "https://ejemplo.com/1", {"url": "https://ejemplo.com/1"}, {"module_color": "#111827"})
            st.add_history_entry("URL", "https://ejemplo.com/1", {"url": "https://ejemplo.com/1"}, {"module_color": "#2563EB"})
            items = st.list_history()
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["design"]["module_color"], "#2563EB")

            # Límite de 20 elementos
            for idx in range(25):
                st.add_history_entry("Text", f"Nota {idx}", {"text": f"Nota {idx}"}, {})
            all_items = st.list_history()
            self.assertEqual(len(all_items), storage.MAX_HISTORY_ITEMS)
            self.assertEqual(all_items[0]["summary"], "Nota 24")

            # Búsqueda por query
            filtered = st.list_history(query="Nota 21")
            self.assertEqual(len(filtered), 1)
            self.assertEqual(filtered[0]["summary"], "Nota 21")

            # Borrado individual y limpieza total
            target_id = filtered[0]["id"]
            self.assertTrue(st.delete_history_entry(target_id))
            self.assertEqual(st.list_history(query="Nota 21"), [])

            st.clear_history()
            self.assertEqual(st.list_history(), [])
            self.assertTrue(os.path.exists(st.history_path))


if __name__ == "__main__":
    unittest.main()
