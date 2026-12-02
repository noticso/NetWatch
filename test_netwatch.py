from unittest.mock import patch
from main import misura_statistiche

with patch('main.misura_rtt') as mock_misura_rtt:
    mock_misura_rtt.side_effect = [10, None, 20.0, 30.0]
    risultati = misura_statistiche("8.8.8.8", b"NetWatch", tentativi = 4)
    assert risultati["pacchetti_inviati"] == 4, "Il numero di pacchetti inviati dovrebbe essere 4"
    assert risultati["pacchetti_ricevuti"] == 3, "Il numero di pacchetti ricevuti dovrebbe essere 3"
    assert risultati["pacchetti_persi"] == 1, "Il numero di pacchetti persi dovrebbe essere 1"
    assert risultati["packet_loss"] == 25.0, "La percentuale di pacchetti persi dovrebbe essere 25.0"
    assert risultati["rtt_min"] == 10.0, "Il tempo minimo di round trip dovrebbe essere 10"
    assert risultati["rtt_max"] == 30.0, "Il tempo massimo di round trip dovrebbe essere 30.0"
    assert risultati["rtt_medio"] == 20.0, "Il tempo medio di round trip dovrebbe essere 20.0"
    print("Test 01 Partial Packet Loss - PASSED")

with patch('main.misura_rtt') as mock_misura_rtt:
    mock_misura_rtt.return_value = None
    risultati = misura_statistiche("8.8.8.8", b"NetWatch", tentativi = 4)
    assert risultati["pacchetti_inviati"] == 4, "Il numero di pacchetti inviati dovrebbe essere 4"
    assert risultati["pacchetti_ricevuti"] == 0, "Il numero di pacchetti ricevuti dovrebbe essere 0"
    assert risultati["pacchetti_persi"] == 4, "Il numero di pacchetti persi dovrebbe essere 4"
    assert risultati["packet_loss"] == 100.0, "La percentuale di pacchetti persi dovrebbe essere 100.0"
    assert risultati["rtt_min"] is None, "Il tempo minimo di round trip dovrebbe essere None"
    assert risultati["rtt_max"] is None, "Il tempo massimo di round trip dovrebbe essere None"
    assert risultati["rtt_medio"] is None, "Il tempo medio di round trip dovrebbe essere None"
    print("Test 02 Total Packet Loss - PASSED")

with patch('main.misura_rtt') as mock_misura_rtt:
    mock_misura_rtt.side_effect = [12.0, 18.0, 24.0, 26.0]
    risultati = misura_statistiche("8.8.8.8", payload=b"NetWatch", tentativi = 4)
    assert risultati["pacchetti_inviati"] == 4, "Il numero di pacchetti inviati dovrebbe essere 4"
    assert risultati["pacchetti_ricevuti"] == 4, "Il numero di pacchetti ricevuti dovrebbe essere 4"
    assert risultati["pacchetti_persi"] == 0, "Il numero di pacchetti persi dovrebbe essere 0"
    assert risultati["packet_loss"] == 0.0, "La percentuale di pacchetti persi dovrebbe essere 0.0"
    assert risultati["rtt_min"] == 12.0, "Il tempo minimo di round trip dovrebbe essere 12.0"
    assert risultati["rtt_max"] == 26.0, "Il tempo massimo di round trip dovrebbe essere 26.0"
    assert risultati["rtt_medio"] == 20.0, "Il tempo medio di round trip dovrebbe essere 20.0"
    print("Test 03 No Packet Loss - PASSED")



try: 
    risultati = misura_statistiche("8.8.8.8", payload=b"NetWatch", tentativi = 0)
except ValueError:
    print("Test 04 Invalid Number of Attempts - PASSED")
else:
    raise AssertionError("Il numero di tentativi deve essere un numero positivo")
        