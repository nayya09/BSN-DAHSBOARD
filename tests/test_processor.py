import unittest
from unittest.mock import patch

import pandas as pd

import processor


class DetectFormColumnsTests(unittest.TestCase):
    def test_new_gform_separates_cif_from_account_and_customer_name(self):
        headers = [
            "Completion time",
            "CIF Nasabah (contoh: 47058173)",
            "Nomor Rekening Nasabah (contoh: 5738204619)",
            "Nama Nasabah (contoh: Umar Akramurrizqi)",
            "Nama Pegawai (contoh: Hadi Himawa)",
        ]

        mapping = processor.detect_columns(pd.DataFrame(columns=headers))

        self.assertEqual(mapping["cif"], headers[1])
        self.assertEqual(mapping["nama_nasabah"], headers[3])
        self.assertEqual(mapping["pegawai"], headers[4])

    def test_header_whitespace_variants_are_normalized(self):
        headers = [
            "Completion time",
            "CIF\u00a0Nasabah",
            "Nama\u00a0Nasabah",
            "Nama Pegawai",
        ]

        mapping = processor.detect_columns(pd.DataFrame(columns=headers))

        self.assertEqual(mapping["cif"], headers[1])
        self.assertEqual(mapping["nama_nasabah"], headers[2])

    def test_process_uses_separate_cif_and_customer_name_columns(self):
        form = pd.DataFrame([{
            "Completion time": "2026-11-25 09:00:00",
            "CIF Nasabah (contoh: 47058173)": "00123456",
            "Nomor Rekening Nasabah (contoh: 5738204619)": "0098765432",
            "Nama Nasabah (contoh: Umar Akramurrizqi)": "Nama Uji",
            "Nama Pegawai (contoh: Hadi Himawa)": "Pegawai Uji",
            "NIP Pegawai (contoh: 1969)": "1234",
            "Jabatan Pegawai": "Customer Service",
            "Kode - Kantor Cabang / Kantor Cabang Pembantu": "767 - MATARAM",
        }])
        source = pd.DataFrame([{
            "nama_nasabah": None,
            "tgl_buka_cif": pd.Timestamp("2026-01-01"),
            "prioritas": pd.NA,
            "kode_outlet": "",
            "nama_outlet": "",
            "tgl_regis_bales": pd.NaT,
            "ketersambungan_bales": "",
        }], index=["00123456"])

        with patch.object(processor, "load_source", return_value=source), patch.object(
            processor, "load_master", return_value=({}, {})
        ):
            result, mapping = processor.process(form)

        self.assertEqual(result.loc[0, "cif_form"], "00123456")
        self.assertEqual(result.loc[0, "cif"], "00123456")
        self.assertEqual(result.loc[0, "nama_nasabah"], "Nama Uji")
        self.assertEqual(result.loc[0, "pegawai"], "Pegawai Uji")
        self.assertEqual(result.loc[0, "status"], "VALID")
        self.assertEqual(result.loc[0, "alasan"], "")
        self.assertEqual(mapping["nama_nasabah"], "Nama Nasabah (contoh: Umar Akramurrizqi)")


class AggregateEligibilityTests(unittest.TestCase):
    def make_rows(self, valid_count, target):
        return pd.DataFrame([{
            "nip": "1234",
            "pegawai": "Pegawai Uji",
            "jabatan": "Customer Service",
            "kode_cabang": "00767",
            "cabang": "KC MATARAM",
            "cluster": "A",
            "target_individu": target,
            "total_target": 10,
            "valid": True,
            "status": "VALID",
            "cif_form": f"cif-{i}",
            "prioritas": 5,
            **{f"k{i}": 1 for i in range(1, 8)},
        } for i in range(valid_count)])

    def test_employee_becomes_eligible_only_after_meeting_individual_target(self):
        below_target, _, _ = processor.aggregate(self.make_rows(1, 2))
        at_target, _, _ = processor.aggregate(self.make_rows(2, 2))

        self.assertFalse(below_target.loc[0, "eligible"])
        self.assertEqual(below_target.loc[0, "reward"], 0)
        self.assertTrue(at_target.loc[0, "eligible"])
        self.assertEqual(at_target.loc[0, "reward"], 2 * processor.C.REWARD_PER_CIF)

    def test_missing_or_zero_target_does_not_make_employee_eligible(self):
        for target in (None, 0):
            with self.subTest(target=target):
                employee, _, _ = processor.aggregate(self.make_rows(1, target))
                self.assertFalse(employee.loc[0, "eligible"])
                self.assertEqual(employee.loc[0, "reward"], 0)


if __name__ == "__main__":
    unittest.main()
