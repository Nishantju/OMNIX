# OMNIX — Supply Chain Intelligence Platform

OMNIX is a Python and Streamlit-based supply-chain management platform designed to simulate and manage a factory-to-warehouse-to-market distribution network.

It integrates inventory, orders, shipments, transportation, workforce, forecasting, optimization, contingency management and analytics into a unified application.

## Key Features

### 1. Inventory Management
- Inventory overview and stock monitoring
- Low-stock identification
- Stock adjustments and movement history
- Inter-warehouse inventory transfers
- Transfer approval and receipt workflows

### 2. Product Management
- Product registration and directory
- Product information management
- SKU-based product identification

### 3. Order Management
- Order creation and product allocation
- Inventory reservation
- Order fulfilment
- Shipment generation
- Order history

### 4. Shipment Management
- Shipment control tower
- Shipment tracking and status management
- Route assignment
- Vehicle and driver assignment
- Shipment delivery workflows

### 5. Transportation and Fleet
- Driver management
- Vehicle registration
- Route management
- Vehicle capacity analysis
- Fleet capacity dashboard

### 6. Workforce Management
- Employee directory
- Shift creation and scheduling
- Attendance management
- Workforce overview

### 7. Demand Forecasting
- Historical demand analysis
- Forecast readiness assessment
- Moving-average demand forecasting
- Forecast history

### 8. Optimization Engine
- Inventory shortage analysis
- Warehouse replenishment recommendations
- Optimization result storage and history
- Read-only optimization recommendations

### 9. Contingency Management
- Incident reporting
- Recovery planning and approvals
- Cargo recovery records
- Incident history and analytics

### 10. Task Management
- Task creation and assignment
- Task status tracking
- Employee task management
- Task analytics

### 11. Analytics and Reports
- Executive overview
- Inventory, order and shipment analytics
- Fleet and workforce analytics
- Contingency analytics
- CSV and ZIP report exports

## Technology Stack

- Python 3.11
- Streamlit
- SQLAlchemy
- SQLite / PostgreSQL
- Pandas
- NumPy
- Plotly
- Scikit-learn
- SciPy
- OR-Tools
- Folium

## Project Structure

```text
OMNIX/
├── app.py
├── config/
├── database/
├── modules/
│   ├── distribution/
│   ├── forecasting/
│   └── workforce/
├── services/
├── utils/
├── data/
├── logs/
├── tests/
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Nishantju/OMNIX.git
cd OMNIX
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

Default configuration:

```env
APP_ENV=development
OMNIX_DEMO_MODE=false
DATABASE_URL=sqlite:///data/omnix_dev.db
```

Edit `.env` if you need a different database configuration.

### 5. Initialize the database

```bash
python -m database.init_db
```

### 6. Create the initial administrator

```bash
python -m services.bootstrap_admin
```

Follow the prompts to create the administrator account.

### 7. Run OMNIX

```bash
python -m streamlit run app.py
```

Open the local Streamlit address displayed in the terminal.

## Local Demonstration Mode

OMNIX supports a local demonstration mode for presentations.

Set the following in your private `.env` file:

```env
OMNIX_DEMO_MODE=true
```

Demo Mode automatically uses the existing active administrator account with employee ID 1.

For normal authentication, set:

```env
OMNIX_DEMO_MODE=false
```

**Security warning:** Never enable administrator Demo Mode on a public deployment. Use normal authentication for deployed environments.

## Database and Security

- Supports SQLite and PostgreSQL through SQLAlchemy.
- Local database files, environment files, logs and backups are excluded from Git.
- Passwords are stored as secure hashes.
- A fresh installation creates its own database and administrator account.
- Never commit database credentials or other secrets.

## Project Status

OMNIX is an actively developed software prototype.

Some operational values and simulation assumptions are illustrative. Forecasting and optimization recommendations should be evaluated against real operational data before production use.

The application is not yet a validated production supply-chain control system.

## Future Development

- Integrated digital-twin simulation
- Transportation optimization
- Multi-objective optimization
- Advanced scenario analysis
- Further operational intelligence

## Author

**Nishant Kumar**

GitHub: https://github.com/Nishantju

## License

No open-source license has been assigned yet. All rights are reserved unless a license is added to this repository.