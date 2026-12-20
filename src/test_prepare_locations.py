"""Regression checks for location grouping: false merges affect map interpretation."""
import unittest
from prepare_locations import parse_location

class LocationsTest(unittest.TestCase):
    def test_equivalent_kilometres(self):
        self.assertEqual(parse_location('Paseo del Bajo KM 1.130')['key'], parse_location('Paseo del Bajo Km. 1,13')['key'])

    def test_duplicate_km_is_safe_but_conflicting_km_is_not(self):
        self.assertEqual(parse_location('P. Illia - AU ILLIA Km 2.4 Sent. Centro Km. 2,4')['kind'], 'road_km')
        self.assertEqual(parse_location('P. Illia - AU ILLIA Km 2.4 Sent. Centro Km. 4')['kind'], 'review')

    def test_preserves_direction(self):
        a = parse_location('Paseo del Bajo Km 1.5 ASCENDENTE')
        b = parse_location('Paseo del Bajo Km 1.5 DESCENDENTE')
        self.assertEqual(a['key'], b['key'])
        self.assertNotEqual(a['directions'], b['directions'])

    def test_same_numbering_block(self):
        self.assertEqual(parse_location('Av. Córdoba 3645')['key'], parse_location('CORDOBA AV. 3699')['key'])
        self.assertNotEqual(parse_location('Av. Córdoba 3699')['key'], parse_location('Av. Córdoba 3700')['key'])

    def test_distinct_similar_streets(self):
        self.assertNotEqual(parse_location('Lavalle 1100')['key'], parse_location('Lavalleja 1100')['key'])
        self.assertNotEqual(parse_location('Sarmiento 3400')['key'], parse_location('Sarmiento AV 3400')['key'])

    def test_intersection_order(self):
        self.assertEqual(parse_location('BOLIVAR y ALSINA, ADOLFO')['key'], parse_location('ALSINA, ADOLFO y BOLIVAR')['key'])
        self.assertEqual(parse_location('9 DE JULIO, AV. Y CORRIENTES, AV.')['kind'], 'intersection')

    def test_ranges(self):
        self.assertEqual(parse_location('Uruguay 300 - 400')['key'], parse_location('Uruguay 350')['key'])
        self.assertEqual(parse_location('Uruguay 300 - 500')['kind'], 'review')

    def test_missing_location(self):
        for value in ['-', 'Piedras 0', 'AV. CORDOBA', 'SIN NOMBRE OFICIAL 47']:
            self.assertEqual(parse_location(value)['kind'], 'review')

    def test_named_street_is_not_highway(self):
        self.assertEqual(parse_location('25 DE MAYO 550')['kind'], 'address_block')
        self.assertEqual(parse_location('AU 25 DE MAYO km 5.5')['kind'], 'road_km')

if __name__ == '__main__':
    unittest.main()
