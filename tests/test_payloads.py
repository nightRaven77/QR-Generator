"""Pruebas unitarias para payloads.py."""

import unittest

import payloads


class TestPayloads(unittest.TestCase):
    def test_format_url_preserves_uppercase_scheme(self):
        self.assertEqual(payloads.format_url("HTTPS://ejemplo.com"), "HTTPS://ejemplo.com")
        self.assertEqual(payloads.format_url("ejemplo.com"), "https://ejemplo.com")
        self.assertEqual(payloads.format_url("   "), "")

    def test_format_whatsapp(self):
        self.assertEqual(payloads.format_whatsapp("+52 55 1234 5678", "Hola mundo"), "https://wa.me/525512345678?text=Hola%20mundo")
        self.assertEqual(payloads.format_whatsapp(""), "")

    def test_format_wifi_modes_and_escaping(self):
        self.assertEqual(
            payloads.format_wifi("Red;Casa", "pass:123", "WPA / WPA2", hidden=True),
            r"WIFI:S:Red\;Casa;T:WPA;P:pass\:123;H:true;;",
        )
        self.assertEqual(
            payloads.format_wifi("RedPublica", "secreto", "NOPASS"),
            "WIFI:S:RedPublica;T:NOPASS;P:;H:false;;",
        )
        self.assertEqual(
            payloads.format_wifi("RedWEP", "12345", "WEP"),
            "WIFI:S:RedWEP;T:WEP;P:12345;H:false;;",
        )

    def test_format_vcard_empty_and_full(self):
        self.assertEqual(payloads.format_vcard("", "", "", "", "", ""), "")
        vc = payloads.format_vcard("Ana", "López", "Org", "+5215512345678", "ana@ejemplo.com", "ejemplo.com")
        self.assertIn("BEGIN:VCARD", vc)
        self.assertIn("FN:Ana López", vc)
        self.assertIn("URL:https://ejemplo.com", vc)
        self.assertIn("END:VCARD", vc)

    def test_format_vcalendar_rfc5545(self):
        cal = payloads.format_vcalendar("Reunión", "Sala 1", "2026-11-15T10:00", "2026-11-15T11:00")
        self.assertTrue(cal.startswith("BEGIN:VCALENDAR"))
        self.assertIn("VERSION:2.0", cal)
        self.assertIn("DTSTART:20261115T100000", cal)
        self.assertIn("DTEND:20261115T110000", cal)
        self.assertTrue(cal.endswith("END:VCALENDAR"))

    def test_validate_geo_and_format(self):
        ok, err = payloads.validate_geo("19.4326", "-99.1332")
        self.assertTrue(ok)
        self.assertEqual(err, "")
        self.assertEqual(payloads.format_geo("19.4326", "-99.1332"), "geo:19.4326,-99.1332")

        ok_bad_lat, msg = payloads.validate_geo("95", "0")
        self.assertFalse(ok_bad_lat)
        self.assertIn("latitud", msg.lower())

        ok_bad_num, _ = payloads.validate_geo("abc", "10")
        self.assertFalse(ok_bad_num)

    def test_format_bitcoin_with_label(self):
        uri = payloads.format_bitcoin("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", "0.01", "Pago QR")
        self.assertEqual(uri, "bitcoin:1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa?amount=0.01&label=Pago%20QR")

    def test_preventive_validators(self):
        # URL
        self.assertEqual(payloads.validate_url(""), (True, ""))
        self.assertEqual(payloads.validate_url("nightraven.studio/app"), (True, ""))
        self.assertEqual(payloads.validate_url("http://localhost:8000"), (True, ""))
        self.assertFalse(payloads.validate_url("sin-dominio")[0])
        self.assertFalse(payloads.validate_url("https://mi sitio.com")[0])

        # Email
        self.assertEqual(payloads.validate_email(""), (True, ""))
        self.assertEqual(payloads.validate_email("contacto@nightraven.studio"), (True, ""))
        self.assertFalse(payloads.validate_email("correo-invalido")[0])

        # Phone
        self.assertEqual(payloads.validate_phone(""), (True, ""))
        self.assertEqual(payloads.validate_phone("+52 55 1234 5678"), (True, ""))
        self.assertFalse(payloads.validate_phone("12345")[0])
        self.assertFalse(payloads.validate_phone("1234567890123456")[0])

        # Wi-Fi
        self.assertEqual(payloads.validate_wifi("", "123", "WPA"), (True, ""))
        self.assertEqual(payloads.validate_wifi("Oficina", "12345678", "WPA"), (True, ""))
        self.assertFalse(payloads.validate_wifi("Oficina", "12345", "WPA")[0])
        self.assertEqual(payloads.validate_wifi("Oficina", "123", "NOPASS"), (True, ""))
        self.assertFalse(payloads.validate_wifi("Oficina", "1234", "WEP")[0])

        # vCalendar dates
        self.assertEqual(payloads.validate_vcalendar_dates("2026-11-15T10:00", "2026-11-15T11:00"), (True, ""))
        self.assertFalse(payloads.validate_vcalendar_dates("fecha-mal", "")[0])
        self.assertFalse(payloads.validate_vcalendar_dates("2026-11-15T12:00", "2026-11-15T10:00")[0])

        # Bitcoin
        self.assertEqual(payloads.validate_bitcoin("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", "0.05"), (True, ""))
        self.assertEqual(payloads.validate_bitcoin("bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", ""), (True, ""))
        self.assertFalse(payloads.validate_bitcoin("direccion_mala", "0.05")[0])
        self.assertFalse(payloads.validate_bitcoin("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa", "-1")[0])

        # vCard
        self.assertEqual(payloads.validate_vcard("+525512345678", "a@b.mx", "https://a.mx"), (True, "", ""))
        ok_vc, _msg, field = payloads.validate_vcard("123", "a@b.mx", "https://a.mx")
        self.assertFalse(ok_vc)
        self.assertEqual(field, "phone")
        ok_vc2, _msg2, field2 = payloads.validate_vcard("", "mal-correo", "")
        self.assertFalse(ok_vc2)
        self.assertEqual(field2, "email")


if __name__ == "__main__":
    unittest.main()
