
## 🛠️ Tecnologías y Herramientas
* **Lenguaje Principal**: Python 3
* **Procesamiento de Datos**: Pandas & NumPy
* **Almacén de Datos (Data Warehouse)**: SQLite (Simulando Google BigQuery a nivel local)
* **API y Servidor Web**: Flask (Python Backend)
* **Frontend**: HTML5, Vanilla CSS3 (Glassmorphism & Flexbox/Grid), Javascript ES6
* **Visualización de Datos**: 
  * [Chart.js](https://www.chartjs.org/) (Gráficos interactivos de líneas, barras y roscas)
  * [Leaflet.js](https://leafletjs.com/) (Mapas interactivos georreferenciados sobre tiles oscuras de CartoDB)

---

---

## 🚀 Instalación y Uso Local

Sigue estos pasos para clonar, instalar y ejecutar el proyecto en tu máquina local:

### 1. Requisitos Previos
* Tener instalado **Python 3.8 o superior**.
* Tener instalado **Git**.

### 2. Configuración del Entorno
Clona este repositorio (o copia los archivos) y accede al directorio del proyecto:

```bash
cd uber
```

Crea un entorno virtual e instala las dependencias:

```bash
# Crear entorno virtual
python -m venv venv

# Activar entorno virtual (Windows)
.\venv\Scripts\activate

# Instalar dependencias
pip install pandas flask requests
```

### 3. Ejecutar Pruebas de Pipeline
Para verificar que el cargador, el transformador estrella y el exportador de base de datos funcionan correctamente, ejecuta:

```bash
python test_pipeline.py
```

### 4. Iniciar la Aplicación Web
Para iniciar el servidor web y abrir el panel analítico en tu navegador automáticamente:

```bash
python run.py
```

El servidor se iniciará en **`http://localhost:5001`**.

---

## 📊 Arquitecturas Implementadas

### Versión 1: Pipeline por Lotes (Batch ETL)
Toma los datos históricos en bruto del dataset TLC Yellow Taxi de Nueva York, los limpia y los divide en tablas de dimensiones y hechos.
* **Modelo Dimensional (Esquema Estrella)**:
  * **Tablas de Dimensión**: `datetime_dim`, `passenger_count_dim`, `trip_distance_dim`, `rate_code_dim`, `pickup_location_dim`, `dropoff_location_dim`, `payment_type_dim`.
  * **Tabla de Hechos**: `fact_table` (contiene métricas de tarifas y llaves foráneas).

### Versión 2: Ingestión mediante API (Streaming)
Simula un flujo en tiempo real de viajes activos de Uber. Al presionar "Start Stream", el frontend se conecta mediante **SSE (Server-Sent Events)** al backend. El backend genera viajes simulados en la ciudad y moneda del país seleccionado, realiza la transformación dimensional en memoria al vuelo y los inserta de forma incremental en la base de datos local actualizando el panel web de inmediato.
