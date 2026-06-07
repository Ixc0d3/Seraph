#  Seraph Escáner de Red y Seguridad de Puertos


 Seraph es una herramienta ligera desarrollada en Python que permite auditar la red local de forma rápida y visual sin requerir permisos de administrador. Escanea los dispositivos conectados y analiza sus puertos abiertos, clasificándolos según estén autorizados o no, de acuerdo con tus políticas de seguridad.

  

## Características

  

* **Descubrimiento Inteligente:** Utiliza barrido de pings (`subprocess`) en paralelo y lectura de tabla ARP para identificar dispositivos conectados sin requerir permisos elevados.

* **Resolución de Hostnames:** Traduce direcciones IP a nombres de host locales (resolución reversa DNS/NetBIOS).

* **Identificación de Fabricantes (MAC Vendor):** Identifica el fabricante o marca del dispositivo (Apple, Intel, Raspberry Pi, Cisco, etc.) usando los primeros bytes de su dirección MAC.

* **Escaneo de Puertos Multihilo:** Verifica el estado de puertos TCP comunes en segundos.

* **Auditoría de Puertos Autorizados:** Te avisa mediante alertas visuales si detecta puertos abiertos que no están marcados como autorizados en tu configuración.

* **Dashboard Premium:** Interfaz web fluida, con tema oscuro moderno, glassmorphism, estadísticas interactivas en tiempo real y buscador/filtros dinámicos.



---

  

## Requisitos Previos

Necesitas tener **Python 3.7+** instalado en tu sistema Windows.
El único requisito externo es la librería **Flask** para levantar el servidor local:


```bash

pip install flask

```
  

---

## Cómo Ejecutar la Aplicación

  

1. **Abrir una terminal** (bash, PowerShell o CMD) en la carpeta del proyecto

2. **Ejecutar el servidor web**:

```bash

python app.py

```


3. **Abrir tu navegador web** e ir a:

```
http://127.0.0.1:5000
```


4. Presiona el botón **"Escanear Red"** en la esquina superior derecha para iniciar el escaneo.


---
## Configuración Personalizada


Puedes hacer clic en el botón **"Configurar Puertos"** en la interfaz para:

1. **Puertos Autorizados:** Cambiar la lista de puertos TCP que consideras seguros para tu red (ej. `80`, `443` para servidores web, `22` para SSH). Cualquier puerto abierto adicional se marcará en rojo como alerta de seguridad.

2. **Puertos Comunes a Escanear:** Modificar los puertos que se analizan. Si deseas escanear más o menos puertos, los editas en esa lista.

3. **Tiempo de Espera:** Ajustar el tiempo máximo de espera por puerto (en segundos). Un valor de `0.3` a `0.5` es ideal para redes locales rápidas.