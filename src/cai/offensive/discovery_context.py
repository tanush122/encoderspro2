import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, IPvAnyAddress

class PortService(BaseModel):
    port: int
    protocol: str = Field(default="tcp")
    service_name: Optional[str] = None
    version: Optional[str] = None
    cpe: Optional[str] = None
    extra_info: Dict[str, Any] = Field(default_factory=dict)

class HostContext(BaseModel):
    ip_address: str
    hostnames: List[str] = Field(default_factory=list)
    os_guess: Optional[str] = None
    status: str = Field(default="up")
    open_ports: List[PortService] = Field(default_factory=list)
    vulnerabilities: List[Dict[str, Any]] = Field(default_factory=list)

class WebTechnology(BaseModel):
    name: str
    version: Optional[str] = None
    category: Optional[str] = None

class WebContext(BaseModel):
    url: str
    server_header: Optional[str] = None
    powered_by: Optional[str] = None
    technologies: List[WebTechnology] = Field(default_factory=list)
    ssl_certificate: Optional[Dict[str, Any]] = None
    discovered_paths: List[str] = Field(default_factory=list)

class DiscoveryContext(BaseModel):
    """
    Structured reconnaissance output gathered by the ReconAgent.
    Acts as the single source of truth for the PlanGenerator.
    """
    target_scope: str
    timestamp: datetime.datetime = Field(default_factory=datetime.datetime.now)
    hosts: List[HostContext] = Field(default_factory=list)
    web_applications: List[WebContext] = Field(default_factory=list)
    network_topology: str = ""
    raw_findings: List[str] = Field(default_factory=list)

    def summary(self) -> str:
        """Returns a brief text summary of the discovery context."""
        summary = f"Discovery Context for {self.target_scope}\n"
        summary += f"Hosts discovered: {len(self.hosts)}\n"
        for host in self.hosts:
            summary += f" - {host.ip_address} ({len(host.open_ports)} open ports)\n"
        summary += f"Web Apps discovered: {len(self.web_applications)}\n"
        return summary
