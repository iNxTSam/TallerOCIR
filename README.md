# Taller. Integración de una aplicación web con Oracle Autonomous Database, Python y Docker - Samuel Enrique Prieto Lozano 20B

**Caso:** EcoRed Circular | **Nivel:** segundo semestre de Ingeniería de Software | **Duración estimada:** 2 horas, con herramientas instaladas.

<img width="596" height="335" alt="image" src="https://github.com/user-attachments/assets/81c05566-e194-4b17-85a2-442086d700bf" />

## Objetivo

Registrar y consultar empresas y materiales desde una aplicación web conectada a Oracle Autonomous Database, probarla desde VS Code y ejecutarla en Docker Desktop.

## Arquitectura

```mermaid
flowchart TD
    U[Navegador] --> F[Frontend HTML CSS JavaScript]
    subgraph Aplicación / contenedor Docker
        F --> B[Backend Python Flask]
    end
    B -->|TLS| O[(Oracle Autonomous Database)]
```

Frontend base: [EcoRed estática](https://github.com/adanbeltran/ecored-estatica). El frontend y backend se ejecutan juntos; la base de datos permanece en OCI. La pantalla de acceso es una simulación: usa datos ficticios.

## Requisitos

- Cuenta OCI con acceso a Autonomous Database.
- Windows, VS Code, Git, Python 3.12, Docker Desktop e Internet.
- Repositorio `ecored-oracle` publicado por el docente.

## Fase 1. Crear la base de datos en Oracle Cloud

### Paso 1.1. Crear la instancia Autonomous Database

1. Ingresa a https://cloud.oracle.com/ y busca **Autonomous Database** (también puede aparecer como Autonomous AI Database).
2. Selecciona **Create Autonomous Database** y el compartimento de trabajo.
3. Configura:

| Parámetro | Valor |
|---|---|
| Display name | EcoRed |
| Database name | ECORED |
| Workload type | Transaction Processing |
| Deployment | Serverless |
| Always Free | Activar si está disponible |
| Administrator | ADMIN |
| Password | Contraseña propia |

Si Always Free no está disponible en la región principal de la cuenta, utiliza una instancia proporcionada por el docente. No contrates recursos de pago sin autorización.

### Paso 1.2. Configurar el acceso a la base de datos

Durante la creación, o posteriormente desde **Network / Edit** o **More actions / Update network access**:

1. Selecciona **Secure access from allowed IPs and VCNs only**.
2. Desactiva **Require mutual TLS (mTLS) authentication**, o habilita TLS sin wallet.
4. Crea la instancia o guarda los cambios. Cuando el estado sea **Available**, verifica que el acceso por TLS esté habilitado y que la lista de acceso esté activa.

> 🎥 **Video de apoyo:** Creación Oracle Autonomous Database.
>
> [Ver video del procedimiento (5 minutos)](https://www.loom.com/share/aa692b26fb5541aa9f5384c66d478923)


### Paso 1.3. Crear el usuario de la aplicación

En la instancia selecciona **Database Actions > SQL**. Ingresa como ADMIN. Ejecuta las siguientes sentencias con **Run Script** (reemplaza la contraseña de ejemplo por una propia, robusta, sin espacios, comillas, # ni $ para facilitar la configuración del taller):

```sql
CREATE USER ecored IDENTIFIED BY "REEMPLAZAR_CONTRASENA";
GRANT CREATE SESSION, CREATE TABLE TO ecored;
ALTER USER ecored QUOTA 20M ON DATA;
```

ADMIN se utiliza solamente para preparar el usuario y sus permisos. ECORED será propietario de sus tablas y el usuario de conexión de Python.

### Paso 1.4. Habilitar el acceso web de ECORED

Sin cerrar la sesión de ADMIN, abre **Administration > Database Users** en Database Actions. Localiza ECORED, edita el usuario, activa **Web Access** y guarda. Verifica que aparezca **REST Enabled** y copia la URL de acceso que aparece en la tarjeta del usuario.

> 🎥 **Video de apoyo:** Creación Usuario Ecored y activar acceso web.
>
> [Ver video del procedimiento (5 minutos)](https://www.loom.com/share/c318aa37f94a4083a7c1ba9152fd332a)


### Paso 1.5. Conectarse como ECORED

Cierra la sesión de ADMIN. Abre la URL copiada e ingresa con el usuario ECORED y su contraseña. Selecciona **SQL** y ejecuta:

```sql
SELECT USER FROM DUAL;
```

El resultado debe ser `ECORED`. No continúes si aparece `ADMIN`.

### Paso 1.6. Crear las tablas del modelo relacional

Una empresa puede publicar varios materiales. Cada publicación pertenece a una empresa.

```mermaid
erDiagram
    EMPRESAS ||--o{ MATERIALES : publica
    EMPRESAS {
        NUMBER id_empresa PK
        VARCHAR2 nombre
        VARCHAR2 nit UK
        VARCHAR2 ciudad
        VARCHAR2 sector
    }
    MATERIALES {
        NUMBER id_material PK
        NUMBER id_empresa FK
        VARCHAR2 tipo_material
        NUMBER cantidad
        VARCHAR2 unidad
        VARCHAR2 ubicacion
    }
```

En la hoja SQL de ECORED, ejecuta el siguiente script con **Run Script**. Las tablas se crearán en su propio esquema.

```sql
CREATE TABLE empresas (
    id_empresa NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR2(120 CHAR) NOT NULL,
    nit VARCHAR2(30 CHAR) NOT NULL UNIQUE,
    ciudad VARCHAR2(80 CHAR) NOT NULL,
    sector VARCHAR2(80 CHAR) NOT NULL
);

CREATE TABLE materiales (
    id_material NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_empresa NUMBER NOT NULL,
    tipo_material VARCHAR2(80 CHAR) NOT NULL,
    cantidad NUMBER NOT NULL CHECK (cantidad > 0),
    unidad VARCHAR2(30 CHAR) NOT NULL,
    ubicacion VARCHAR2(120 CHAR) NOT NULL,
    CONSTRAINT fk_material_empresa FOREIGN KEY (id_empresa)
        REFERENCES empresas (id_empresa)
);
```

Las claves primarias identifican los registros. La clave foránea garantiza que cada material pertenezca a una empresa existente. Oracle genera los identificadores automáticamente.

### Paso 1.7. Verificar las tablas

```sql
SELECT * FROM empresas;
SELECT * FROM materiales;
```

Al principio estarán vacías. Comprueba también que pertenecen al usuario conectado:

```sql
SELECT table_name FROM user_tables
WHERE table_name IN ('EMPRESAS', 'MATERIALES');
```

> 🎥 **Video de apoyo:** Login con usuario ECORED y Creación de tablas.
>
> [Ver video del procedimiento (5 minutos)](https://www.loom.com/share/4d4c8fd35ecb4fa19491d29dca44240f)

## Fase 2. Clonar el código fuente

### Paso 2.1. Clonar el repositorio

En PowerShell (terminal de VS Code), una vez publicado por el docente:

```powershell
git clone https://github.com/adanbeltran/ecored-oracle.git
cd ecored-oracle
code .
```

### Paso 2.2. Identificar los archivos

```text
ecored-oracle/
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
└── .dockerignore
```

`frontend/` contiene la interfaz; `app.py` contiene el backend; `requirements.txt` contiene las dependencias. No se requiere programar el frontend ni el backend.

## Fase 3. Configurar la conexión a Oracle

### Paso 3.1. Obtener la cadena de conexión

En la instancia de OCI, selecciona **Database connection**. En **TLS authentication**, selecciona **TLS** (no Mutual TLS). Copia la cadena completa del servicio `ecored_low` (o el servicio LOW mostrado por OCI), sin el nombre del alias ni el signo igual que lo separa del descriptor. Debe ser el descriptor que empieza por `(description=`. No necesitas descargar un wallet.

### Paso 3.2. Crear el archivo de variables de entorno

```powershell
Copy-Item .env.example .env
```

Abre `.env` y reemplaza los valores de ejemplo:

```dotenv
DB_USER=ECORED
DB_PASSWORD=REEMPLAZAR
DB_DSN=REEMPLAZAR_CON_CADENA_TLS
```

Pega el descriptor TLS completo en una sola línea y sin comillas externas. Usa la contraseña del usuario ECORED, no la de ADMIN. No publiques `.env` ni lo muestres en el video.

## Fase 4. Ejecutar y probar desde VS Code

### Paso 4.1. Instalar las dependencias

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Paso 4.2. Ejecutar el backend

```powershell
.\.venv\Scripts\python.exe app.py
```

Abre http://localhost:5000/api/estado. El resultado esperado es:

```json
{"esquema":"ECORED","estado":"ok"}
```

Si falla, verifica la IP autorizada, el estado Available, la cadena TLS y las credenciales.

### Paso 4.3. Registrar una empresa

Abre http://localhost:5000, utiliza el acceso simulado y registra:

| Campo | Valor |
|---|---|
| Nombre | Reciclar Bogotá |
| NIT | 900123456-1 |
| Ciudad | Bogotá |
| Sector | Reciclaje |

Pulsa **Guardar empresa**.

### Paso 4.4. Registrar un material

En Materiales registra:

| Campo | Valor |
|---|---|
| Empresa | Reciclar Bogotá |
| Tipo de material | Cartón |
| Cantidad | 80 |
| Unidad | kg |
| Ubicación | Bodega principal |

Pulsa **Guardar publicación**.

### Paso 4.5. Verificar la información en Oracle

En Database Actions, ingresa con ECORED y ejecuta:

```sql
SELECT * FROM empresas;
SELECT * FROM materiales;
```

Comprueba la relación entre ambas tablas:

```sql
SELECT e.nombre, m.tipo_material, m.cantidad, m.unidad
FROM empresas e
JOIN materiales m ON e.id_empresa = m.id_empresa;
```

Detén el backend con `Ctrl+C`.

## Fase 5. Construir y ejecutar el contenedor Docker

### Paso 5.1. Crear el Dockerfile

En la carpeta principal crea un archivo `Dockerfile` sin extensión:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY frontend/ frontend/
EXPOSE 5000
CMD ["python", "app.py"]
```

`FROM` selecciona Python, `WORKDIR` establece la carpeta de trabajo, `COPY` copia archivos, `RUN` instala dependencias, `EXPOSE` documenta el puerto y `CMD` inicia el backend.

### Paso 5.2. Construir la imagen

Abre Docker Desktop y ejecuta en la terminal:

```powershell
docker build -t ecored-oracle:v1 .
docker images
```

En **Images** comprueba que aparezca `ecored-oracle:v1`.

### Paso 5.3. Ejecutar el contenedor

```powershell
docker run -d --name ecored-container -p 127.0.0.1:8080:5000 --env-file .env ecored-oracle:v1
```

`-p` conecta el puerto 8080 local con el 5000 del contenedor. `--env-file` proporciona las variables de conexión sin incorporarlas a la imagen. En Docker Desktop selecciona **Containers** y comprueba el estado del contenedor.

### Paso 5.4. Probar la aplicación

Abre http://localhost:8080. Ingresa con el acceso simulado, comprueba los registros existentes y registra otra empresa y otro material. Verifica los nuevos datos en Oracle con las consultas del paso 4.5.

### Paso 5.5. Comprobar la persistencia de los datos

```powershell
docker stop ecored-container
docker start ecored-container
```

Vuelve a abrir http://localhost:8080 y comprueba que los registros continúan disponibles.

# Entregable y Evidencias — Despliegue y Persistencia en Oracle Cloud (OCI) y Docker

## Fase 2: Configuración del entorno, conexión a Oracle Autonomous Database y despliegue en Docker

### Paso 1: Clonación del código fuente
* **Procedimiento y propósito:** Se clonó el repositorio base (`ecored-oracle`) en el entorno local y se abrió en Visual Studio Code para inspeccionar la arquitectura del proyecto, la estructura de carpetas (`frontend/`) y el código del servidor backend (`app.py`).
* **Evidencias:**

![Clonación del repositorio ecored-oracle y verificación de los archivos del proyecto](capturas/fase-2/01-terminal.png)

![Proyecto abierto en VS Code con la estructura de archivos y app.py](capturas/fase-2/02-vscode.png)

* **Interpretación de resultados:** Se confirmó que el proyecto cuenta con los archivos base necesarios (`app.py`, `requirements.txt` y la carpeta `frontend/`), listos para configurar las dependencias y credenciales de conexión hacia la nube.

---

### Paso 2: Obtención de la cadena de conexión (TNS)
* **Procedimiento y propósito:** Desde la consola de Oracle Cloud Infrastructure (OCI), en el apartado de conexión de la base de datos autónoma (*Autonomous Database*), se copió la cadena de conexión (*Connection String*) correspondiente al perfil deseado para permitir que la aplicación ubique el servicio en la red.
* **Evidencia:**

<img width="1247" height="92" alt="Copio la cadena de conexion" src="https://github.com/user-attachments/assets/bc35380b-279b-4ead-a7ae-f8acb6a2ace8" />

* **Interpretación de resultados:** Se obtuvo el descriptor TNS exacto con los parámetros de host, puerto y protocolo TCPS necesarios para establecer una comunicación cifrada con la base de datos en OCI.

---

### Paso 3: Configuración de variables de entorno (`.env`)
* **Procedimiento y propósito:** Se creó y configuró el archivo `.env` en la raíz del proyecto a partir de la plantilla de ejemplo, definiendo el usuario de la base de datos, contraseña, cadena de conexión y rutas de acceso al Wallet, manteniendo las credenciales aisladas del código fuente.
* **Evidencia:**

<img width="1920" height="1080" alt="Configuración de archivo .env" src="https://github.com/user-attachments/assets/513f4a59-3ba4-4fdc-ae34-d043d20ca29e" />

* **Interpretación de resultados:** La aplicación quedó parametrizada para leer sus variables de configuración de forma segura sin exponer información sensible en el repositorio.

---

### Paso 4: Preparación del entorno, configuración de Wallet y lanzamiento del backend
* **Procedimiento y propósito:** Se descargó y descomprimió el *Wallet* de seguridad de OCI en la carpeta `Wallet_ECORED/`, se registró la dirección IP pública local en la lista de control de acceso (ACL) de la base de datos en OCI para autorizar el tráfico entrante, se instalaron las dependencias de Python en un entorno virtual y se ejecutó el servidor backend.
* **Evidencias:**

<img width="756" height="26" alt="Configuración de entorno" src="https://github.com/user-attachments/assets/8e45e2e7-42bc-47e3-8065-854bbdb8b479" />
<img width="1920" height="1080" alt="Descarga de Wallet y configuración OCI" src="https://github.com/user-attachments/assets/a3a48597-51d2-4e2e-8ee9-c612065c2171" />
<img width="917" height="143" alt="Variables y Wallet" src="https://github.com/user-attachments/assets/145f4568-7de9-4f14-bf20-a5b673c14bd5" />
<img width="295" height="60" alt="Autorización de IP en OCI" src="https://github.com/user-attachments/assets/aa8b4b4c-c3f6-4152-a9c6-7cd23d4c987a" />
<img width="286" height="242" alt="Ejecución del backend" src="https://github.com/user-attachments/assets/10f0fc6d-bf3d-4e2e-ab3b-e98326b464e4" />

* **Interpretación de resultados:** El servidor Flask/Python inició correctamente en el puerto configurado sin errores de autenticación mutua (mTLS), demostrando que tanto el Wallet como la regla de firewall (ACL) en OCI permitieron el enlace.

  * **Dificultades o errores encontrados:**
  * **Error de conexión por falta del Wallet y configuración de acceso:** Al intentar conectar el backend con Oracle Autonomous Database, la conexión fallaba porque el driver de Oracle requiere obligatoriamente los certificados de seguridad del **Wallet** (autenticación mTLS) y que la dirección IP pública de origen esté autorizada en la nube.
  * **Causa:** Por seguridad, Oracle Cloud bloquea cualquier conexión externa que no presente el paquete de certificados cifrados (`.sso` / `.p12`) del Wallet y cuya IP no esté registrada en la Lista de Control de Acceso (ACL). De igual forma, al pasar a Docker, si no se copiaba la carpeta `Wallet_ECORED/` dentro de la imagen, el contenedor quedaba aislado sin los certificados y tampoco lograba conectarse.
  * **Solución aplicada:** Se descargó el Wallet desde OCI, se ubicó en la carpeta `Wallet_ECORED/` del proyecto, se configuró su ruta en el archivo `.env`, se añadió la IP local en la ACL de OCI y, finalmente, se agregó la instrucción `COPY Wallet_ECORED/ Wallet_ECORED/` en el `Dockerfile`.
  * **Verificación de funcionamiento:** Se comprobó consultando el endpoint de verificación de conexión del backend y ejecutando inserciones y consultas tanto desde el entorno local como dentro del contenedor Docker, confirmando que la base de datos respondía sin errores de autenticación.

---

### Paso 5: Verificación de conexión con la base de datos
* **Procedimiento y propósito:** Se realizó una consulta al endpoint de estado/salud de la API para validar que el backend estuviera respondiendo peticiones HTTP y conectado activamente a Oracle Autonomous Database.
* **Evidencia:**
<img width="520" height="130" alt="Verificación de conexión" src="https://github.com/user-attachments/assets/ae4fd1e6-6d72-4752-b878-b2ae7b1a8183" />

* **Interpretación de resultados:** La respuesta exitosa confirma la comunicación bidireccional entre el entorno local y el motor de base de datos en la nube.

---

### Paso 6: Registro de empresas desde la aplicación
* **Procedimiento y propósito:** A través de la interfaz web del proyecto, se ingresaron nuevos registros de empresas para probar las operaciones de escritura (`INSERT`) hacia la base de datos remota.
* **Evidencias:**

<img width="1920" height="1080" alt="Formulario ingreso de empresas" src="https://github.com/user-attachments/assets/0af82e21-f2aa-4526-b3b5-3fd29282167a" />
<img width="1581" height="339" alt="Listado de empresas registradas" src="https://github.com/user-attachments/assets/15c0710e-8495-4951-a113-06e055f28bd2" />

* **Interpretación de resultados:** Los datos enviados desde el frontend fueron procesados por la API y almacenados correctamente, reflejándose de inmediato en la vista de consulta.

---

### Paso 7: Registro de materiales desde la aplicación
* **Procedimiento y propósito:** Se realizó el registro de materiales asociados en la plataforma para verificar la integridad referencial y el correcto funcionamiento de las demás entidades del modelo de datos.
* **Evidencia:**

<img width="1920" height="1080" alt="Ingreso de material" src="https://github.com/user-attachments/assets/5b42fbf0-b547-4e1d-955d-2c657de799f4" />

* **Interpretación de resultados:** El sistema aceptó y confirmó la creación de los registros de materiales sin conflictos de llaves foráneas ni errores de validación.

---

### Paso 8: Verificación directa mediante consultas SQL
* **Procedimiento y propósito:** Se ejecutaron sentencias `SELECT` directamente en el cliente SQL de Oracle para corroborar que la información ingresada desde la interfaz web quedó persistida físicamente en las tablas de la base de datos en la nube.
* **Evidencias:**

<img width="1920" height="1080" alt="Consulta SQL de verificación 1" src="https://github.com/user-attachments/assets/d0b255b1-47b0-4955-9955-39b7b1e5f3d0" />
<img width="1920" height="1080" alt="Consulta SQL de verificación 2" src="https://github.com/user-attachments/assets/f97316fe-2535-444a-9a04-e007345eda06" />

* **Interpretación de resultados:** Los registros consultados en SQL coinciden exactamente con los ingresados en la aplicación, confirmando la persistencia real en OCI.

---

## Fase 3: Contenerización con Docker y pruebas de persistencia

### Paso 1: Creación y ajuste del `Dockerfile`
* **Procedimiento y propósito:** Se redactó el `Dockerfile` basado en `python:3.12-slim` para empaquetar la aplicación, instalar sus dependencias y exponer el puerto `5000`. Posteriormente, se editó el archivo para incorporar explícitamente la carpeta `Wallet_ECORED/` dentro de la imagen (`COPY Wallet_ECORED/ Wallet_ECORED/`).
* **Evidencias:**

<img width="1920" height="1080" alt="Preparación inicial del Dockerfile" src="https://github.com/user-attachments/assets/ab73eaee-f804-4be8-b315-fe6b20cc46b1" />

<img width="1920" height="1080" alt="Edición del Dockerfile para añadir Wallet" src="https://github.com/user-attachments/assets/1b86133d-ec60-4138-88e4-99fc25ae6afc" />

* **Dificultades y soluciones aplicadas:**
  * *Problema identificado:* Al estructurar el contenedor inicialmente, el contenedor aislado no tenía acceso a los certificados de seguridad del *Wallet* almacenados en la máquina anfitriona, lo que impediría la conexión mTLS con Oracle Cloud.
  * *Solución:* Se añadió la instrucción `COPY Wallet_ECORED/ Wallet_ECORED/` en el `Dockerfile` y se verificó que la carpeta no estuviera excluida en el archivo `.dockerignore`, garantizando que los archivos de certificados formen parte del sistema de archivos interno de la imagen.
* **Uso de Inteligencia Artificial:**
  * *Cómo se utilizó:* Se consultó a un asistente de IA (Gemini) compartiendo una captura del entorno de desarrollo y el contenido del `Dockerfile` para determinar la sintaxis correcta de inclusión del Wallet en la imagen.
  * *Solución proporcionada:* La IA indicó agregar la línea `COPY Wallet_ECORED/ Wallet_ECORED/` después de copiar el frontend y recomendó verificar el archivo `.dockerignore` y la capitalización del nombre `Dockerfile`.
  * *Comprobación de validez:* Se validó reconstruyendo la imagen con `docker build` sin errores y verificando que el contenedor arrancara y se conectara exitosamente a Oracle Autonomous Database.

---

### Paso 2: Construcción de la imagen e inicio del contenedor
* **Procedimiento y propósito:** Se construyó la imagen Docker y se ejecutó el contenedor inyectando las variables de entorno en tiempo de ejecución (sin quemar credenciales en la imagen) y mapeando el puerto `5000` hacia el host local.
* **Evidencias:**

<img width="1038" height="51" alt="Comando de inicio del contenedor" src="https://github.com/user-attachments/assets/ebfa77e1-249a-40e5-b5dc-559b13a222a5" />

<img width="1920" height="1080" alt="Contenedor de Docker en ejecución" src="https://github.com/user-attachments/assets/9942cba1-19ab-4bda-a763-8e093e89ee8a" />

* **Interpretación de resultados:** El contenedor quedó activo y escuchando peticiones, ejecutando la aplicación de manera aislada y portátil mientras se comunica con la base de datos externa en OCI.

---

### Paso 3: Inserción de nuevos datos desde el contenedor
* **Procedimiento y propósito:** Accediendo a la aplicación desplegada dentro del contenedor Docker, se registraron nuevos datos para validar que el flujo completo (Frontend contenerizado -> Backend contenerizado -> Oracle Cloud) operara igual que en el entorno nativo.
* **Evidencias:**

<img width="1920" height="1080" alt="Inserción de nuevos datos desde Docker 1" src="https://github.com/user-attachments/assets/7c206059-1668-4af1-b836-a8ba081c5943" />
<img width="1920" height="1080" alt="Inserción de nuevos datos desde Docker 2" src="https://github.com/user-attachments/assets/cff903f6-c706-4398-a78d-dcb0441e111a" />

* **Interpretación de resultados:** Las operaciones de escritura desde el contenedor funcionaron sin inconvenientes, demostrando que el empaquetado con el Wallet integrado resolvió correctamente la autenticación segura.

---

### Paso 4: Reinicio del contenedor y comprobación de persistencia
* **Procedimiento y propósito:** Se detuvo el contenedor en ejecución (`docker stop`) y se volvió a iniciar (`docker start`) para simular un ciclo de reinicio o redespliegue de infraestructura y comprobar que el estado de los datos no depende del ciclo de vida efímero del contenedor.
* **Evidencias:**

<img width="611" height="92" alt="Detención y reinicio del contenedor" src="https://github.com/user-attachments/assets/ea30e7ee-9818-4806-8b0e-4a883650797d" />

<img width="1920" height="1080" alt="Comprobación de persistencia 1" src="https://github.com/user-attachments/assets/46ee3782-4315-4058-9336-02b140ca1bc1" />
<img width="1920" height="1080" alt="Comprobación de persistencia 2" src="https://github.com/user-attachments/assets/fc3779d6-387c-4084-812d-b5c29b636a7e" />

<img width="1920" height="1080" alt="image" src="https://github.com/user-attachments/assets/9ee53f41-bd9c-4d0f-ab8e-a6815ea97caf" />


* **Interpretación de resultados:** Tras reiniciar el contenedor, todos los registros creados previamente (tanto en local como desde Docker) permanecieron intactos. Esto confirma el desacoplamiento exitoso entre la capa de cómputo sin estado (*stateless* en Docker) y la capa de persistencia en la nube (Oracle Autonomous Database).


## Referencias

- [Crear una instancia Autonomous Database](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/autonomous-provision.html)
- [Configurar acceso TLS](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/support-tls-mtls-authentication.html)
- [Conectar Python sin wallet](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/connecting-python-tls.html)
- [Crear usuarios de base de datos](https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/manage-users-create.html)
- [Habilitar Database Actions para usuarios de base de datos](https://docs.oracle.com/en/cloud/paas/autonomous-database/serverless/adbsb/connect-database-actions.html)
