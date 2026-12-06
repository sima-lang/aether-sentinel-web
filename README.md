# 🛡️ Aether Sentinel Web v6.0

**Professional Network Security Assessment Tool**

Aether Sentinel is a modern, web-based network scanner built with Python FastAPI and vanilla JavaScript. It replaces legacy CLI tools with an interactive dashboard, real-time WebSocket updates, and advanced device identification.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.12+-green.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-teal.svg)

## ✨ Features

-   **Real-time Scanning:** Multi-threaded port scanning without Nmap dependency (pure Python sockets).
-   **Smart Device ID:** Identifies vendors via IEEE OUI database + manual overrides for Keenetic/TP-Link. Handles private MACs correctly.
-   **Web Interface:** Dark-themed dashboard with tabs (Devices, Vulnerabilities, Settings, Reports), live search, and JSON export.
-   **Secure Auth:** Uses `pkexec` (PolicyKit) for privileged network access without running the whole app as root.
-   **OS Detection & Risk Analysis:** Automatic OS fingerprinting and vulnerability scoring based on open ports.
-   **Splash Screen:** Cinematic entry animation with system initialization effects.

## 🚀 Installation & Usage

### Prerequisites
-   Python 3.12+
-   Linux/macOS (Windows support via ARP fallback)
-   `policykit-1` (for `pkexec`)

### Setup
1.  Clone the repository:
    ```bash
    git clone https://github.com/YOUR_USERNAME/aether-sentinel-web.git
    cd aether-sentinel-web
    ```
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  Download Vendor Database (Optional but recommended):
    ```bash
    mkdir -p data
    curl -o data/vendors.json https://raw.githubusercontent.com/nicko170/mac-vendor-lookup/master/data/mac-vendors.json
    ```

### Run
Start the launcher (requests admin privileges via GUI dialog):
```bash
python launcher.py
