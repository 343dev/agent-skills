import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / 'scripts'))
from collect import screen_sdn


def record(address, ticker):
    xml = f'''<sdnList><publshInformation><Publish_Date>01/01/2026</Publish_Date></publshInformation>
    <sdnEntry><uid>1</uid><lastName>Test</lastName><idList><id>
    <idType>Digital Currency Address - {ticker}</idType><idNumber>{address}</idNumber>
    </id></idList></sdnEntry></sdnList>'''
    return xml.encode()


class OfacNetworkV17Tests(unittest.TestCase):
    def test_eth_annotation_is_not_assumed_for_other_evm_networks(self):
        address = '0x' + 'a' * 40
        for network, expected in [('ethereum', 'exact_network_match'),
                                  ('polygon', 'cross_network_identifier_match'),
                                  ('arbitrum', 'cross_network_identifier_match')]:
            with self.subTest(network=network):
                result = screen_sdn(record(address, 'ETH'), address, network)
                self.assertEqual(result['network_applicability'], expected)
                self.assertEqual(result['matches'][0]['currency_annotation'], 'Digital Currency Address - ETH')
                self.assertEqual(result['aml_risk'], 'UNKNOWN')

    def test_tron_bitcoin_and_xrpl_exact_annotations(self):
        cases = [('tron', 'TRX', 'TJRabPrwbZy45sbavfcjinPJC18kjpRTv8'),
                 ('bitcoin', 'BTC', '1BoatSLRHtKNngkdXEeobR76b53LETtpyT'),
                 ('xrpl', 'XRP', 'r' + 'a' * 24)]
        for network, ticker, address in cases:
            with self.subTest(network=network):
                result = screen_sdn(record(address, ticker), address, network)
                self.assertEqual(result['network_applicability'], 'exact_network_match')

    def test_unknown_and_invalid_applicability_are_not_exact_matches(self):
        address = '0x' + 'a' * 40
        self.assertEqual(screen_sdn(record(address, 'OTHER'), address, 'ethereum')['network_applicability'],
                         'unknown_applicability')
        self.assertEqual(screen_sdn(record(address, 'ETH'), 'not-an-address', 'ethereum')['network_applicability'],
                         'invalid_format')


if __name__ == '__main__':
    unittest.main()
