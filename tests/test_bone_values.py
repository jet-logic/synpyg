import unittest
from xml.etree import ElementTree as ET

from synpyg.animated import Animated
from synpyg.base import Param
from synpyg.layer import Layer
from synpyg.value import Bone, BonePair, List
from synpyg.xmlio import SIFParseError, _parse_value


GUID_A = "D8C6A54B7AE6416E03DDE03707B68FC8"
GUID_B = "FD4245C71EB51C3BB53001CE14EE3F04"


class BoneValueTests(unittest.TestCase):
    def parse_value(self, value):
        return _parse_value(value.to_xml_element(ET), fps=24.0, where=value.tag)

    def test_bone_coerces_guid_string_and_preserves_identity(self):
        bone = Bone.coerce(GUID_A)
        self.assertIsInstance(bone, Bone)
        self.assertEqual(bone.data, GUID_A)
        self.assertEqual(bone.guid, GUID_A)
        self.assertEqual(bone.bone_guid, GUID_A)
        self.assertIs(Bone.coerce(bone), bone)

    def test_bone_accepts_mapping(self):
        bone = Bone.coerce({"guid": GUID_A, "id": "bone-a"})
        self.assertEqual(bone.guid, GUID_A)
        self.assertEqual(bone.id, "bone-a")

    def test_bone_requires_non_empty_string_guid(self):
        for value in (None, "", 1, True, object()):
            with self.subTest(value=value), self.assertRaises((TypeError, ValueError)):
                Bone(value)

    def test_bone_serializes_as_native_bone_object_reference(self):
        bone = Bone(GUID_A, id="bone-a")
        element = bone.to_xml_element(ET)
        self.assertEqual(element.tag, "bone")
        self.assertEqual(element.attrib, {
            "type": "bone_object", "id": "bone-a", "guid": GUID_A,
        })
        self.assertEqual(len(element), 0)

    def test_bone_value_round_trips(self):
        original = Bone(GUID_A, id="bone-a")
        parsed = self.parse_value(original)
        self.assertIsInstance(parsed, Bone)
        self.assertEqual(parsed.guid, original.guid)
        self.assertEqual(parsed.id, original.id)

    def test_bone_is_not_animatable(self):
        self.assertFalse(Bone.animatable)
        with self.assertRaises(TypeError):
            Animated(Bone)


class BonePairValueTests(unittest.TestCase):
    def parse_value(self, value):
        return _parse_value(value.to_xml_element(ET), fps=24.0, where=value.tag)

    def test_bone_pair_accepts_two_bones(self):
        pair = BonePair(Bone(GUID_A), Bone(GUID_B))
        self.assertEqual(pair.first.guid, GUID_A)
        self.assertEqual(pair.second.guid, GUID_B)

    def test_bone_pair_coerces_tuple_and_mapping(self):
        tuple_pair = BonePair.coerce((GUID_A, GUID_B))
        map_pair = BonePair.coerce({"first": GUID_A, "second": GUID_B})
        self.assertEqual((tuple_pair.first.guid, tuple_pair.second.guid), (GUID_A, GUID_B))
        self.assertEqual((map_pair.first.guid, map_pair.second.guid), (GUID_A, GUID_B))

    def test_bone_pair_rejects_invalid_shapes(self):
        for value in ((), (GUID_A,), (GUID_A, GUID_B, GUID_A), {"first": GUID_A}):
            with self.subTest(value=value), self.assertRaises((TypeError, ValueError, KeyError)):
                BonePair.coerce(value)

    def test_bone_pair_serializes_native_composite(self):
        pair = BonePair(GUID_A, GUID_B)
        element = pair.to_xml_element(ET)
        self.assertEqual(element.tag, "composite")
        self.assertEqual(element.get("type"), "pair_bone_object_bone_object")
        self.assertEqual(element.find("first/bone").get("guid"), GUID_A)
        self.assertEqual(element.find("second/bone").get("guid"), GUID_B)
        self.assertEqual(element.find("first/bone").get("type"), "bone_object")

    def test_bone_pair_round_trips(self):
        original = BonePair(GUID_A, GUID_B, id="pair-a")
        parsed = self.parse_value(original)
        self.assertIsInstance(parsed, BonePair)
        self.assertEqual((parsed.first.guid, parsed.second.guid), (GUID_A, GUID_B))
        self.assertEqual(parsed.id, "pair-a")

    def test_bone_pair_inside_list_round_trips(self):
        original = List([BonePair(GUID_A, GUID_B), BonePair(GUID_B, GUID_A)])
        parsed = self.parse_value(original)
        self.assertIsInstance(parsed, List)
        self.assertEqual(len(parsed.data), 2)
        self.assertTrue(all(isinstance(item, BonePair) for item in parsed.data))
        self.assertEqual(parsed.data[1].first.guid, GUID_B)

    def test_bone_pair_requires_bone_values(self):
        with self.assertRaises((TypeError, ValueError)):
            BonePair(GUID_A, object())

    def test_bone_pair_is_not_animatable(self):
        self.assertFalse(BonePair.animatable)
        with self.assertRaises(TypeError):
            Animated(BonePair)


class BoneXMLValidationTests(unittest.TestCase):
    def test_bone_reference_without_guid_is_rejected(self):
        xml = ET.fromstring('<bone type="bone_object"/>')
        with self.assertRaisesRegex(SIFParseError, "GUID"):
            _parse_value(xml, fps=24.0, where="param/bone")

    def test_bone_with_unrecognized_type_is_rejected(self):
        xml = ET.fromstring(f'<bone type="bone_valuenode" guid="{GUID_A}"/>')
        with self.assertRaisesRegex(Exception, "unsupported bone representation"):
            _parse_value(xml, fps=24.0, where="param/bone")

    def test_bone_reference_with_children_is_rejected(self):
        xml = ET.fromstring(
            f'<bone type="bone_object" guid="{GUID_A}"><name/></bone>'
        )
        with self.assertRaisesRegex(SIFParseError, "cannot contain children"):
            _parse_value(xml, fps=24.0, where="param/bone")

    def test_bone_pair_missing_member_is_rejected(self):
        xml = ET.fromstring(
            '<composite type="pair_bone_object_bone_object">'
            f'<first><bone type="bone_object" guid="{GUID_A}"/></first>'
            '</composite>'
        )
        with self.assertRaisesRegex(SIFParseError, "second"):
            _parse_value(xml, fps=24.0, where="param/bones")

    def test_bone_pair_rejects_unexpected_child(self):
        xml = ET.fromstring(
            '<composite type="pair_bone_object_bone_object">'
            f'<first><bone type="bone_object" guid="{GUID_A}"/></first>'
            f'<second><bone type="bone_object" guid="{GUID_B}"/></second>'
            '<extra/>'
            '</composite>'
        )
        with self.assertRaisesRegex(SIFParseError, "unexpected child"):
            _parse_value(xml, fps=24.0, where="param/bones")

    def test_unrelated_composite_type_remains_unsupported(self):
        xml = ET.fromstring('<composite type="some_other_pair"/>')
        with self.assertRaisesRegex(Exception, "unsupported value"):
            _parse_value(xml, fps=24.0, where="param/value")


class BoneParameterIntegrationTests(unittest.TestCase):
    def test_bone_and_bone_pair_work_as_declared_layer_params(self):
        class BoneParamLayer(Layer):
            bone = Param(Bone)
            pair = Param(BonePair)

        layer = BoneParamLayer("test_bones", version="0.1")
        layer.bone = GUID_A
        layer.pair = (GUID_A, GUID_B)
        element = layer.to_xml_element(ET)
        self.assertEqual(element.find("param[@name='bone']/bone").get("guid"), GUID_A)
        pair = element.find("param[@name='pair']/composite")
        self.assertEqual(pair.get("type"), "pair_bone_object_bone_object")
        self.assertEqual(pair.find("second/bone").get("guid"), GUID_B)


if __name__ == "__main__":
    unittest.main()
