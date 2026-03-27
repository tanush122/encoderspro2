import pytest
from cai.offensive.discovery_context import DiscoveryContext, HostContext, PortService
from cai.offensive.intent_analyzer import IntentAnalyzer

def test_discovery_context_creation():
    context = DiscoveryContext(target_scope="test.local")
    
    port = PortService(port=80, service_name="http")
    host = HostContext(ip_address="192.168.1.100", open_ports=[port])
    
    context.hosts.append(host)
    
    assert len(context.hosts) == 1
    assert context.hosts[0].ip_address == "192.168.1.100"
    assert context.hosts[0].open_ports[0].port == 80
    assert "test.local" in context.summary()

def test_intent_analyzer():
    assert IntentAnalyzer.analyze("Hello, how are you?") == "agentic"
    assert IntentAnalyzer.analyze("Can you write a python script?") == "agentic"
    assert IntentAnalyzer.analyze("scan the network with nmap please") == "offensive"
    assert IntentAnalyzer.analyze("I need to exploit this box") == "offensive"
    assert IntentAnalyzer.analyze("") == "agentic"
    assert IntentAnalyzer.analyze(None) == "agentic"
