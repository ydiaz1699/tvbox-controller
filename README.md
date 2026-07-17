# TVBox Controller

Control remoto inteligente para **Android TV Box** con MGAndroid via ADB por red.

Motor de decisión multinivel que navega la app por **resource-id** (no coordenadas), haciéndolo independiente de la resolución de la TV.

---

## Arquitectura

```
Home Assistant / n8n / Panel Web
              │
              ▼
    FastAPI (puerto 8550)
              │
      Decision Engine
              │
   ┌──────────┼──────────────┐
   │          │              │
   ▼          ▼              ▼
Nivel 1    Nivel 2      Nivel 3-5
resource-id  texto     OCR / CV / IA
   │          │              │
   └──────────┼──────────────┘
              │
              ▼
       uiautomator2
              │
         ADB TCP:5555
              │
              ▼
      Android TV Box
        (MGAndroid)
```

---

## Motor de Decisión (5 Niveles)

| Nivel | Motor | Velocidad | Confianza | Cuándo se usa |
|-------|-------|-----------|-----------|---------------|
| 1 | resource-id | Instantáneo | 99% | Siempre primero |
| 2 | Texto visible | Rápido | 95% | Si el ID no matchea |
| 3 | OCR (PaddleOCR) | ~1s | 85% | Texto en imágenes |
| 4 | Computer Vision | ~2s | 75% | Iconos sin texto |
| 5 | LLM Vision (GPT-4o) | ~3s | 90% | Fallback inteligente |

El motor intenta nivel 1, si falla sube al 2, y así sucesivamente.

---

## Requisitos

- **Python 3.10+**
- **TV Box** con ADB habilitado por red (`adb tcpip 5555`)
- **MGAndroid** instalada en el TV Box
- Docker (opcional, para despliegue en homelab)

---

## Instalación

### Opción 1: Docker (recomendado para homelab)

```bash
git clone https://github.com/ydiaz1699/tvbox-controller.git
cd tvbox-controller

# Configurar
cp .env.example .env
nano .env  # Editar TVBOX_IP

# Levantar
docker compose up -d
```

### Opción 2: Python directo

```bash
git clone https://github.com/ydiaz1699/tvbox-controller.git
cd tvbox-controller

pip install -r requirements.txt

# Configurar
export TVBOX_IP=192.168.1.50

# Ejecutar API
uvicorn app:app --host 0.0.0.0 --port 8550
```

---

## Setup del TV Box (una sola vez)

```bash
# Conectar por USB al TV Box y habilitar ADB por red:
adb tcpip 5555

# Verificar desde el NAS/PC:
adb connect 192.168.1.50:5555
adb devices
```

---

## Uso

### B) Como librería Python (lo más directo)

```python
from mgandroid import MGAndroidController

mg = MGAndroidController()
mg.connect()

# Abrir la app
mg.open()

# Navegar
mg.go_live()
mg.go_movies()
mg.go_series()
mg.go_anime()

# Canales
print(mg.current_channel())  # "ESPN HD"
mg.channel_up()
mg.channel_down()

# Panel de canales
mg.open_channel_panel()
mg.select_channel_category("Copa Mundial")
mg.click_channel("FOX Sports HD")
mg.search_channel("ESPN")

# Acciones rápidas
mg.open_settings()
mg.open_history()
mg.open_favorites()

# Info
print(mg.status())
print(mg.version())
```

### A) API REST (para Home Assistant / n8n)

```bash
# Navegación
curl -X POST http://192.168.1.X:8550/live
curl -X POST http://192.168.1.X:8550/movies
curl -X POST http://192.168.1.X:8550/series
curl -X POST http://192.168.1.X:8550/anime

# Canales
curl -X POST http://192.168.1.X:8550/channel \
  -H "Content-Type: application/json" \
  -d '{"name": "ESPN HD"}'

curl -X POST http://192.168.1.X:8550/channel/up
curl -X POST http://192.168.1.X:8550/channel/down

# Búsqueda
curl -X POST http://192.168.1.X:8550/search \
  -d '{"query": "FOX"}'

# Lista de canales
curl http://192.168.1.X:8550/channels?category=Lista

# Estado
curl http://192.168.1.X:8550/status

# Control remoto
curl -X POST http://192.168.1.X:8550/volume/up
curl -X POST http://192.168.1.X:8550/volume/down
curl -X POST http://192.168.1.X:8550/volume/mute
curl -X POST http://192.168.1.X:8550/media/playpause

# Acciones rápidas
curl -X POST http://192.168.1.X:8550/home
curl -X POST http://192.168.1.X:8550/back
curl -X POST http://192.168.1.X:8550/settings
curl -X POST http://192.168.1.X:8550/history
curl -X POST http://192.168.1.X:8550/favorites

# Screenshot
curl -X POST http://192.168.1.X:8550/screenshot

# Gestión de la app
curl -X POST http://192.168.1.X:8550/app/open
curl -X POST http://192.168.1.X:8550/app/restart
```

### C) Motor inteligente (lenguaje natural)

```bash
# El motor decide automáticamente qué nivel usar
curl -X POST http://192.168.1.X:8550/action \
  -H "Content-Type: application/json" \
  -d '{"goal": "Poner ESPN HD"}'

curl -X POST http://192.168.1.X:8550/action \
  -d '{"goal": "Ir a películas"}'

curl -X POST http://192.168.1.X:8550/action \
  -d '{"goal": "Buscar FOX Sports"}'

curl -X POST http://192.168.1.X:8550/action \
  -d '{"goal": "Abrir ajustes"}'
```

Respuesta:
```json
{
  "success": true,
  "level": 1,
  "method": "resource_id",
  "details": "click vod_category_name='PELÍCULA'",
  "confidence": 1.0
}
```

---

## Home Assistant

### rest_command (configuration.yaml)

```yaml
rest_command:
  tv_live:
    url: "http://192.168.1.X:8550/live"
    method: POST

  tv_movies:
    url: "http://192.168.1.X:8550/movies"
    method: POST

  tv_channel:
    url: "http://192.168.1.X:8550/channel"
    method: POST
    content_type: "application/json"
    payload: '{"name": "{{ channel }}"}'

  tv_action:
    url: "http://192.168.1.X:8550/action"
    method: POST
    content_type: "application/json"
    payload: '{"goal": "{{ goal }}"}'

  tv_volume_up:
    url: "http://192.168.1.X:8550/volume/up"
    method: POST

  tv_volume_down:
    url: "http://192.168.1.X:8550/volume/down"
    method: POST
```

### Automatizaciones

```yaml
# Poner canal al llegar a casa
automation:
  - alias: "TV ESPN al llegar"
    trigger:
      - platform: zone
        entity_id: person.alex
        zone: zone.home
        event: enter
    action:
      - service: rest_command.tv_channel
        data:
          channel: "ESPN HD"

# Apagar TV a medianoche
  - alias: "TV off medianoche"
    trigger:
      - platform: time
        at: "00:00:00"
    action:
      - service: rest_command.tv_action
        data:
          goal: "home"
```

### Sensor de canal actual

```yaml
sensor:
  - platform: rest
    name: "TV Canal Actual"
    resource: "http://192.168.1.X:8550/status"
    value_template: "{{ value_json.channel }}"
    scan_interval: 30
```

---

## Estructura del Proyecto

```
tvbox-controller/
├── app.py              # FastAPI REST API
├── device.py           # uiautomator2 wrapper
├── mgandroid.py        # Controlador MGAndroid
├── actions.py          # Acciones de alto nivel
├── engine.py           # Decision Engine (5 niveles)
├── ocr.py              # PaddleOCR (Nivel 3)
├── vision.py           # OpenCV (Nivel 4)
├── llm_vision.py       # GPT-4o / Claude (Nivel 5)
├── config.py           # Configuración (env vars)
├── ids.yaml            # Mapa completo de resource-ids
├── requirements.txt    # Dependencias Python
├── Dockerfile          # Container
├── docker-compose.yml  # Orquestación
├── .env.example        # Variables de entorno
├── screenshots/        # Capturas
├── dumps/              # XML dumps
├── logs/               # Logs
└── templates/          # Templates CV (iconos)
```

---

## Endpoints API

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/` | Info del servicio |
| GET | `/health` | Health check |
| GET | `/status` | Estado del TV + app |
| POST | `/connect` | Reconectar |
| POST | `/live` | Ir a TV en vivo |
| POST | `/series` | Ir a Series |
| POST | `/movies` | Ir a Películas |
| POST | `/anime` | Ir a Anime |
| POST | `/special` | Ir a Especial |
| POST | `/home` | Volver al home |
| POST | `/back` | Presionar back |
| POST | `/settings` | Abrir ajustes |
| POST | `/history` | Abrir historial |
| POST | `/favorites` | Abrir favoritos |
| POST | `/channel` | Sintonizar canal `{"name":"..."}` |
| POST | `/channel/up` | Canal siguiente |
| POST | `/channel/down` | Canal anterior |
| GET | `/channels` | Lista de canales `?category=Lista` |
| POST | `/search` | Buscar `{"query":"..."}` |
| POST | `/key` | Keycode `{"keycode": 19}` |
| POST | `/volume/up` | Subir volumen |
| POST | `/volume/down` | Bajar volumen |
| POST | `/volume/mute` | Silenciar |
| POST | `/media/playpause` | Play/Pausa |
| POST | `/screenshot` | Captura de pantalla |
| GET | `/screenshot/latest` | Descargar último screenshot |
| POST | `/app/open` | Abrir MGAndroid |
| POST | `/app/restart` | Reiniciar MGAndroid |
| POST | `/action` | Motor inteligente `{"goal":"..."}` |
| GET | `/ha/live` | HA compatible (GET) |
| GET | `/ha/channel/{name}` | HA compatible (GET) |
| GET | `/ha/status` | HA compatible (GET) |

---

## IDs Conocidos de MGAndroid

El archivo `ids.yaml` contiene el mapa completo extraído del APK:

| Sección | IDs principales |
|---------|-----------------|
| Home | `iv_logo`, `tv_version`, `iv_setting`, `history_btn`, `fav_btn`, `vod_category_name` |
| Live | `rl_live`, `ijk_player`, `tv_live_title`, `tv_main_speed` |
| Panel canales | `program_view`, `recycler_channel`, `tv_live_name`, `tv_live_pos`, `iv_fav` |
| VOD | `vod_category_name`, `tv_vod_name`, `vod_play_btn`, `vod_filter_btn` |
| Settings | `setting_root`, `setting_account`, `setting_epg` |
| Playback | `btn_play`, `btn_forward`, `btn_backward`, `iv_fullscreen` |

---

## Variables de Entorno

| Variable | Default | Descripción |
|----------|---------|-------------|
| `TVBOX_IP` | `192.168.1.50` | IP del TV Box |
| `TVBOX_ADB_PORT` | `5555` | Puerto ADB |
| `API_HOST` | `0.0.0.0` | Host de la API |
| `API_PORT` | `8550` | Puerto de la API |
| `ENGINE_LEVELS` | `1,2,3` | Niveles habilitados |
| `OCR_ENABLED` | `true` | Habilitar OCR |
| `OCR_LANG` | `es` | Idioma OCR |
| `LLM_ENABLED` | `false` | Habilitar LLM |
| `LLM_PROVIDER` | `openai` | openai / anthropic |
| `LLM_API_KEY` | | API key del LLM |
| `LLM_MODEL` | `gpt-4o-mini` | Modelo a usar |
| `LOG_LEVEL` | `INFO` | Nivel de logs |

---

## Keycodes Android TV

| Keycode | Valor | Descripción |
|---------|-------|-------------|
| HOME | 3 | Ir al inicio |
| BACK | 4 | Retroceder |
| DPAD_UP | 19 | Arriba |
| DPAD_DOWN | 20 | Abajo |
| DPAD_LEFT | 21 | Izquierda |
| DPAD_RIGHT | 22 | Derecha |
| DPAD_CENTER | 23 | OK / Enter |
| VOLUME_UP | 24 | Subir volumen |
| VOLUME_DOWN | 25 | Bajar volumen |
| ENTER | 66 | Enter |
| MENU | 82 | Menú |
| PLAY_PAUSE | 85 | Play/Pausa |
| MUTE | 164 | Silenciar |

---

## Roadmap

- [ ] Panel web (control desde el celular)
- [ ] Integración con n8n (webhooks)
- [ ] Monitoreo de streams (detectar buffering)
- [ ] Notificaciones Telegram si un canal falla
- [ ] Soporte multi-dispositivo (varias TVs)
- [ ] EPG scraping (guía de programación)
- [ ] Grabación programada (captura de pantalla en horarios)
- [ ] Dashboard Grafana con métricas de uso
