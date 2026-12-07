# Documentación API REST

Base del servidor:

```text
https://us-central1-grand-safe-band.cloudfunctions.net/api
```
## 1 - Listado de endpoints

| CONJUNTO | MÉTODO | URL | DESCRIPCIÓN |
| --- | --- | --- | --- |
| Users | GET | `/grandsafelife/api/v1/users/{user_id}` | Consulta un usuario por UID. |
| Users | GET | `/grandsafelife/api/v1/users/by-email?email={email}` | Consulta un usuario por email. |
| Users | POST | `/grandsafelife/api/v1/users` | Crea o reemplaza un usuario. |
| Users | PATCH | `/grandsafelife/api/v1/users/{user_id}` | Actualiza un usuario. |
| Users | POST | `/grandsafelife/api/v1/users/{user_id}/notifications_token` | Guarda el token FCM del usuario. |
| Users | DELETE | `/grandsafelife/api/v1/users/{user_id}/notifications_token` | Elimina el token FCM del usuario. |
| Users | GET | `/grandsafelife/api/v1/users/{user_id}/secondary_notifications_config` | Consulta las preferencias de avisos secundarios. |
| Users | POST | `/grandsafelife/api/v1/users/{user_id}/secondary_notifications_config` | Guarda las preferencias de avisos secundarios. |
| Homes | GET | `/grandsafelife/api/v1/homes/{home_id}` | Consulta un hogar. |
| Homes | POST | `/grandsafelife/api/v1/homes` | Crea o reemplaza un hogar. |
| Homes | PATCH | `/grandsafelife/api/v1/homes/{home_id}` | Actualiza un hogar; la app de monitores lo usa para enviar invitaciones. |
| Homes | DELETE | `/grandsafelife/api/v1/homes/{home_id}` | Elimina un hogar. |
| Homes | POST | `/grandsafelife/api/v1/homes/{home_id}/invitation/accept` | Acepta una invitación al hogar. |
| Homes | DELETE | `/grandsafelife/api/v1/homes/{home_id}/members/{user_id}` | Quita un miembro del hogar. |
| Devices | GET | `/grandsafelife/api/v1/devices/{device_id}` | Consulta un dispositivo. |
| Devices | POST | `/grandsafelife/api/v1/devices` | Crea o reemplaza un dispositivo. |
| Devices | PATCH | `/grandsafelife/api/v1/devices/{device_id}/name` | Cambia el nombre del dispositivo. |
| Devices | PATCH | `/grandsafelife/api/v1/devices/{device_id}/location` | Guarda o borra su ubicación. |
| Devices | DELETE | `/grandsafelife/api/v1/devices/{device_id}` | Elimina un dispositivo. |
| Devices | POST | `/grandsafelife/api/v1/devices/{device_id}/notifications_token` | Guarda el token FCM del dispositivo. |
| Devices | DELETE | `/grandsafelife/api/v1/devices/{device_id}/notifications_token` | Elimina el token FCM del dispositivo. |
| Devices | GET | `/grandsafelife/api/v1/users/{owner_id}/devices` | Lista dispositivos por propietario. |
| Devices | GET | `/grandsafelife/api/v1/homes/{home_id}/devices` | Lista dispositivos por hogar. |
| Devices | GET | `/grandsafelife/api/v1/devices/{device_id}/location` | Consulta la ubicación del dispositivo. |
| Devices | POST | `/grandsafelife/api/v1/wristband-app-keep-alive` | Registra actividad de la app de la pulsera. |
| Devices | POST | `/grandsafelife/api/v1/wristband-ble-status` | Informa el estado de la conexión BLE. |
| Devices | POST | `/grandsafelife/api/v1/wristband-battery` | Informa el nivel de batería. |
| Devices | POST | `/grandsafelife/api/v1/wristband-state` | Informa si la pulsera está puesta. |
| Devices Stats | GET | `/grandsafelife/api/v1/devices/{device_id}/stats` | Consulta el resumen de métricas. |
| Devices Stats | POST | `/grandsafelife/api/v1/wristband-add-daily-steps` | Suma pasos al total diario. |
| Alarms | GET | `/grandsafelife/api/v1/devices/{device_id}/alarms` | Consulta las alarmas. |
| Alarms | PUT | `/grandsafelife/api/v1/devices/{device_id}/alarms` | Reemplaza todas las alarmas. |
| Fall detection | POST | `/grandsafelife/api/v1/fall-detection` | Clasifica un evento y avisa si hay caída. |
| Panic Button | POST | `/grandsafelife/api/v1/panic` | Envía una alerta de pánico. |

## 2 - Convenciones y respuestas comunes

Todos los endpoints requieren:

```http
Authorization: Bearer <firebase_id_token>
```

Los bodies se envían como JSON con `Content-Type: application/json`.
Los campos de los ejemplos son obligatorios salvo que se indique lo contrario.
En bodies con campos definidos se rechazan campos adicionales, excepto en los
objetos internos de detección de caídas. Los mapas libres de usuarios, hogares
y datos de dispositivos admiten cualquier valor JSON.

Salvo indicación contraria, el éxito devuelve HTTP `200`. Las operaciones sin
resultado usan este cuerpo, sin campo `resp`:

```json
{"op_status": 0, "brief": "Operation completed successfully"}
```

Las consultas y operaciones con resultado agregan `resp`, que puede ser un
objeto, un ID o `null`, según el endpoint. Los documentos de los ejemplos son
ilustrativos: sus campos dependen de los datos guardados.

| OP STATUS | BRIEF |
| ---: | --- |
| 0 | `Operation completed successfully` |
| 1 | `Fall detected` |
| 2 | `Fall not detected` |
| 3 | `Processing request failed` |
| 4 | `Insufficient permissions` |
| 5 | `Unauthorized access` |
| 6 | `Fall detected without notification recipients` |
| 7 | `User not registered` |
| 8 | `Monitors Notified` |
| 9 | `Panic alert without notification recipients` |
| 10 | `Device link lost` |

Errores comunes a todas las rutas:

- HTTP `422`: falta `Authorization`, falta el body, JSON inválido o campos inválidos.
  Devuelve `detail`, sin `op_status` ni `brief`. La validación ocurre antes de autenticar.

  Ejemplo: petición sin el header obligatorio `Authorization`.

  ```json
  {
    "detail": [
      {"type": "missing", "loc": ["header", "Authorization"], "msg": "Field required", "input": null}
    ]
  }
  ```

- HTTP `401`: el header está presente, pero la autenticación falla.
  Devuelve `{"op_status": 5, "brief": "Unauthorized access"}`.
- HTTP `403`: permisos insuficientes, cuando el endpoint los comprueba.
  Devuelve `{"op_status": 4, "brief": "Insufficient permissions"}` salvo el
  error de vínculo descrito más abajo.
- HTTP `404` para una ruta inexistente: `{"detail": "Not Found"}`.
- HTTP `405` para un método no admitido: `{"detail": "Method Not Allowed"}`,
  con header `Allow`, que indica los métodos permitidos. Por ejemplo, existe
  `POST /grandsafelife/api/v1/users/{user_id}/notifications_token`, pero si se
  intenta acceder con `PUT` a esa misma URL, devuelve `405`. `HEAD` no está habilitado.

- HTTP `500`: error interno del servidor, por ejemplo al acceder a la base de
  datos, enviar notificaciones o ejecutar el detector. No tiene un cuerpo JSON
  común garantizado. Si el detector devuelve explícitamente un código de error,
  la respuesta incluye `op_status: 3` y `resp.error_code`.

### Vínculo de la pulsera

Telemetría, pasos, ubicación por PATCH, token del dispositivo, caídas y pánico
exigen que el UID autenticado coincida con `owner_id` y sea administrador del
hogar guardado en `device.home_id`.

- HTTP `403`, `{"op_status": 10, "brief": "Device link lost"}`: dispositivo
  inexistente, propietario distinto, `home_id` ausente u hogar inexistente.
- HTTP `403`, `op_status: 4`: el propietario no tiene rol `admin` en ese hogar.

`deviceUID` se usa en los bodies de caídas y pánico; la telemetría y los pasos
usan `device_id`. Ambos deben ser strings no vacíos ni compuestos solo por espacios.

### Redirecciones

Usar las rutas sin barra final. Si se agrega una barra a una ruta existente,
se devuelve HTTP `307`, cuerpo vacío y header `Location`, conservando el query
string. El cliente debe seguirlo con el mismo método, body y `Authorization`.

## 3 - Users

Las rutas de usuarios requieren autenticación. Solo las rutas de
`secondary_notifications_config` comprueban además que el UID coincida con
`user_id`; las demás no realizan esa comprobación en esta capa HTTP.

### `GET /grandsafelife/api/v1/users/{user_id}`

Consulta por UID. **Body:** no se envía.

**Respuesta:** el usuario en `resp`, o `null` si no existe. Ejemplo:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "id": "user_001",
    "name": "Juan Pérez",
    "email": "juan@example.com",
    "homes": {"home_001": {"home_name": "Casa", "role": "admin"}},
    "secondary_notifications_config": {"battery": true, "worn": true, "ble": true}
  }
}
```

### `GET /grandsafelife/api/v1/users/by-email?email={email}`

Consulta por email. El query `email` es obligatorio y no puede ser vacío;
no se valida su formato como dirección de correo. **Body:** no se envía.

**Respuesta:** mismo formato que la consulta por UID, con el usuario en `resp`
o `null` si no se encuentra.

### `POST /grandsafelife/api/v1/users`

Crea o reemplaza un usuario. **Body:**

```json
{"user_id": "user_001", "data": {"name": "Juan Pérez", "email": "juan@example.com", "homes": {}}}
```

`user_id` es opcional y admite `null`; si se omite se genera un ID. Si se
proporciona como string, debe tener al menos un carácter. `data` es un objeto
obligatorio y admite `{}` y campos adicionales. Un `id` dentro de `data` no
selecciona el documento. El servidor impone las preferencias `battery`, `worn`
y `ble` en `true`, incluso si `data` incluye otros valores para ese mapa.

**Respuesta:**

```json
{"op_status": 0, "brief": "Operation completed successfully", "resp": {"user_id": "user_001"}}
```

### `PATCH /grandsafelife/api/v1/users/{user_id}`

Actualiza el usuario de la ruta. **Body:** objeto libre de campos parciales;
admite `{}`, valores `null`, mapas, listas y rutas con puntos.

```json
{"name": "Juan P. Pérez", "avatar": null, "homes.home_001.role": "observer"}
```

Los campos omitidos se conservan; enviar `homes` reemplaza el mapa completo.
El UID destino puede ser distinto del autenticado.

**Respuesta:** éxito común (`op_status: 0`, sin `resp`).

### `POST /grandsafelife/api/v1/users/{user_id}/notifications_token`

Guarda o reemplaza el único token FCM del usuario. **Body:**

```json
{"token": "token_fcm"}
```

`token` debe contener al menos un carácter que no sea espacio. No admite `null`.

**Respuesta:** éxito común. Si el repositorio informa que el usuario no existe,
HTTP `404` con `{"op_status": 7, "brief": "User not registered"}`.

### `DELETE /grandsafelife/api/v1/users/{user_id}/notifications_token`

Elimina el token del usuario. **Body:** no se envía; no se compara el token anterior.

**Respuesta:** éxito común. Esta ruta no comprueba un resultado de inexistencia
ni construye una respuesta `404` propia.

### `GET /grandsafelife/api/v1/users/{user_id}/secondary_notifications_config`

Consulta las preferencias del propio usuario autenticado. **Body:** no se envía.
Los campos ausentes se consideran `true`, sin escribir esos valores al consultar.

**Respuesta:**

```json
{"op_status": 0, "brief": "Operation completed successfully", "resp": {"battery": true, "worn": false, "ble": true}}
```

Otro UID: HTTP `403`, `op_status: 4`. Usuario inexistente: HTTP `404`,
`op_status: 7`.

### `POST /grandsafelife/api/v1/users/{user_id}/secondary_notifications_config`

Guarda las preferencias del propio usuario. **Body:** los tres booleanos
JSON son obligatorios; no admite strings, números, `null` ni campos adicionales.

```json
{"battery": true, "worn": false, "ble": true}
```

**Respuesta:** mismo formato que el GET, con los valores guardados en `resp`.
Otro UID: HTTP `403`, `op_status: 4`. Usuario inexistente: HTTP `404`, `op_status: 7`.

`false` excluye al usuario de los avisos de batería (`battery`), pulsera quitada
(`worn`) o BLE desconectado (`ble`). Estas preferencias no afectan a caídas ni pánico.

## 4 - Homes

### `GET /grandsafelife/api/v1/homes/{home_id}`

Consulta un hogar. Requiere que el usuario esté en `members`. **Body:** no se envía.

**Respuesta:** el hogar en `resp`. Ejemplo:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {"id": "home_001", "name": "Casa", "members": {"user_001": {"role": "admin"}}}
}
```

Hogar inexistente o usuario ajeno: HTTP `403`, `op_status: 4`.

### `POST /grandsafelife/api/v1/homes`

Crea o reemplaza un hogar. **Body:**

```json
{"home_id": "home_001", "data": {"name": "Casa", "members": {"user_001": {"role": "admin"}}}}
```

`home_id` es opcional y admite `null`; si se omite se genera un ID. Un string
no puede ser vacío. `data` es un objeto obligatorio, admite `{}` y campos libres.
Si el ID ya existe, el solicitante debe ser administrador de ese hogar;
en caso contrario devuelve HTTP `403`, `op_status: 4`. No se exige ese rol
para crear un ID nuevo ni se agrega automáticamente al creador en esta capa.

**Respuesta:**

```json
{"op_status": 0, "brief": "Operation completed successfully", "resp": "home_001"}
```

### `PATCH /grandsafelife/api/v1/homes/{home_id}`

Actualiza un hogar. La app de monitores lo usa para enviar invitaciones,
agregando al usuario al mapa `members` con rol `pending`.
Requiere rol `admin`. **Body:** objeto libre de campos
parciales; admite `{}`, valores `null` y rutas con puntos.

```json
{"name": "Nueva casa"}
```

**Respuesta:** éxito común. Hogar inexistente o sin rol `admin`: HTTP `403`,
`op_status: 4`.

### `DELETE /grandsafelife/api/v1/homes/{home_id}`

Elimina el hogar. Requiere rol `admin`. **Body:** no se envía.

**Respuesta:** éxito común. Hogar inexistente o sin rol `admin`: HTTP `403`,
`op_status: 4`.

### `POST /grandsafelife/api/v1/homes/{home_id}/invitation/accept`

Acepta la invitación del usuario autenticado. **Body:** no se envía.
Su entrada en `members` debe tener rol `pending` u `observer`; también admite
repetir la aceptación si ya es observador.

**Respuesta:** éxito común. Hogar inexistente, miembro ausente u otro rol:
HTTP `403`, `op_status: 4`.

### `DELETE /grandsafelife/api/v1/homes/{home_id}/members/{user_id}`

Quita al miembro indicado. Puede hacerlo el propio usuario o un administrador
del hogar. **Body:** no se envía.

**Respuesta:** éxito común. Hogar inexistente, solicitante no autorizado o
miembro objetivo con rol `admin`: HTTP `403`, `op_status: 4`.
Si el miembro ya no figura en el hogar, la ruta igualmente solicita eliminar
sus referencias y devuelve éxito.

## 5 - Devices

### `GET /grandsafelife/api/v1/devices/{device_id}`

Consulta un dispositivo por ID. Requiere autenticación; esta ruta no comprueba
pertenencia al hogar. **Body:** no se envía.

**Respuesta:** documento en `resp` o `null` si no existe. Ejemplo:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {"id": "band_001", "name": "Pulsera", "type": "pulsera", "owner_id": "user_001", "home_id": "home_001", "battery": 87, "is_active": true}
}
```

### `POST /grandsafelife/api/v1/devices`

Crea o reemplaza un dispositivo. **Body:**

```json
{
  "device_id": "band_001",
  "data": {"name": "Pulsera", "type": "pulsera", "owner_id": "user_001", "home_id": "home_001", "battery": 80}
}
```

`device_id` es opcional y admite `null`; si se omite se genera un ID. Un string
no puede ser vacío. `data` es obligatorio y admite campos libres. El solicitante
debe administrar `data.home_id` y, si el dispositivo ya existe, también su hogar
actual. Si no cumple, devuelve HTTP `403`, `op_status: 4`.

Para `type: "pulsera"`, si se omite `battery` o es `null`, se conserva la batería
previa; si no hay un valor previo se usa `100`.

**Respuesta:**

```json
{"op_status": 0, "brief": "Operation completed successfully", "resp": "band_001"}
```

### `PATCH /grandsafelife/api/v1/devices/{device_id}/name`

Cambia el nombre. Requiere rol `admin` en el hogar del dispositivo. **Body:**

```json
{"name": "Pulsera de Ana"}
```

El nombre debe contener al menos un carácter que no sea espacio.

**Respuesta:** éxito común. Dispositivo inexistente o sin rol `admin`:
HTTP `403`, `op_status: 4`.

### `PATCH /grandsafelife/api/v1/devices/{device_id}/location`

Guarda o borra la ubicación. Exige el vínculo de la pulsera. **Body:**

```json
{"coords": {"lat": -34.6037, "long": -58.3816}}
```

`coords` es obligatorio y admite `null`. Para borrar, enviar `{"coords": null}`;
se guardan ambas coordenadas en `null`. Latitud: −90 a 90; longitud: −180 a 180.
Ambos valores deben ser finitos. No admite campos adicionales en `coords`.

**Respuesta:** éxito común; errores de vínculo según las convenciones generales.

### `DELETE /grandsafelife/api/v1/devices/{device_id}`

Elimina el dispositivo. Requiere rol `admin` en su hogar. **Body:** no se envía.

**Respuesta:** éxito común. Dispositivo inexistente o sin rol `admin`:
HTTP `403`, `op_status: 4`.

### `POST /grandsafelife/api/v1/devices/{device_id}/notifications_token`

Guarda o reemplaza el token FCM del dispositivo. Exige el vínculo de la pulsera.
**Body:**

```json
{"token": "token_fcm"}
```

`token` debe contener al menos un carácter que no sea espacio y no admite `null`.

**Respuesta:** éxito común; errores de vínculo según las convenciones generales.
Si el repositorio informa que ya no existe el dispositivo al actualizar,
HTTP `404` con `{"op_status": 3, "brief": "Processing request failed"}`.

### `DELETE /grandsafelife/api/v1/devices/{device_id}/notifications_token`

Elimina el token FCM del dispositivo. Exige el vínculo de la pulsera.
**Body:** no se envía.

**Respuesta:** éxito común; errores de vínculo según las convenciones generales.
Si el repositorio informa que ya no existe el dispositivo al actualizar,
HTTP `404`, `op_status: 3`.

### `GET /grandsafelife/api/v1/users/{owner_id}/devices`

Lista los dispositivos del propietario indicado. Requiere autenticación;
no comprueba que `owner_id` coincida con el UID autenticado. **Body:** no se envía.

**Respuesta:** mapa de dispositivos por ID en `resp`, o `{}` si no hay resultados.

```json
{"op_status": 0, "brief": "Operation completed successfully", "resp": {"band_001": {"id": "band_001", "type": "pulsera", "battery": 87}}}
```

### `GET /grandsafelife/api/v1/homes/{home_id}/devices`

Lista los dispositivos del hogar, incluidos hubs. Requiere autenticación;
esta ruta no comprueba pertenencia al hogar. **Body:** no se envía.

**Respuesta:** mismo formato que la consulta por propietario: mapa por ID en
`resp`, o `{}` sin resultados.

### `GET /grandsafelife/api/v1/devices/{device_id}/location`

Consulta la ubicación. Requiere pertenecer al hogar del dispositivo.
**Body:** no se envía.

**Respuesta:**

```json
{"op_status": 0, "brief": "Operation completed successfully", "resp": {"lat": -34.6037, "long": -58.3816}}
```

`resp` puede ser `null` si no hay ubicación o contener ambas coordenadas en `null`
si se borraron. Dispositivo u hogar inexistente, sin hogar asignado o usuario
ajeno: HTTP `403`, `op_status: 4`.

### Telemetría de la pulsera

Los cuatro POST siguientes exigen el vínculo de la pulsera y no admiten campos
adicionales. `device_id` es un string obligatorio que no puede estar vacío ni
contener solo espacios. Todos devuelven éxito común; los errores de vínculo
se describen en las convenciones generales.

BLE desconectado, batería baja y pulsera quitada avisan a los miembros del hogar
con token y la preferencia correspondiente habilitada. Se omiten tokens vacíos
y duplicados. Sin destinatarios, el reporte igualmente devuelve éxito.

### `POST /grandsafelife/api/v1/wristband-app-keep-alive`

Registra actividad de la app con hora del servidor. **Body:**

```json
{"device_id": "band_001"}
```

Guarda `app_keep_alive`; no recibe una fecha del teléfono ni cambia BLE.

**Respuesta:** éxito común.

### `POST /grandsafelife/api/v1/wristband-ble-status`

Informa la conexión Bluetooth. **Body:**

```json
{"device_id": "band_001", "connected": false}
```

`connected` es un booleano JSON estricto. Guarda `ble_connected`; no renueva
el keep alive. Cada reporte con `false` puede enviar un aviso de desconexión;
esta ruta no suprime reportes repetidos.

**Respuesta:** éxito común.

### `POST /grandsafelife/api/v1/wristband-battery`

Informa el nivel de batería. **Body:**

```json
{"device_id": "band_001", "level": 30}
```

`level` es un entero JSON estricto entre `0` y `100`; no admite strings,
booleanos ni decimales. Guarda el nivel y avisa una vez por umbral:

| Aviso al alcanzar o bajar de | Se reactiva solo al superar |
| --- | --- |
| 30% | 32% |
| 20% | 22% |
| 10% | 12% |

Sin estado previo, todos los umbrales están habilitados. Si un reporte alcanza
varios, envía solo el más crítico y consume todos los alcanzados. El estado
persiste por dispositivo. Sin destinatarios o si falla el envío posterior,
el umbral queda consumido y no hay reintento automático.

**Respuesta:** éxito común, sin incluir el nivel ni el umbral en `resp`.

### `POST /grandsafelife/api/v1/wristband-state`

Informa si la pulsera está puesta. **Body:**

```json
{"device_id": "band_001", "state": "NOT_WORN"}
```

`state` admite solo `WORN` y `NOT_WORN`; guarda `is_worn` en `true` o `false`.
No cambia BLE ni keep alive. Cada reporte `NOT_WORN` puede enviar un aviso;
esta ruta no suprime reportes repetidos.

**Respuesta:** éxito común.

## 6 - Devices Stats

### `GET /grandsafelife/api/v1/devices/{device_id}/stats`

Consulta las métricas. Requiere pertenecer al hogar del dispositivo.
**Body:** no se envía.

**Respuesta:** resumen calculado, sin campo `id`. Ejemplo:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "today_steps": 123,
    "weekly_steps": {"monday": 100, "tuesday": 123},
    "falls_current_month": 1,
    "falls_previous_month": 2,
    "sedentarism_level": "Moderate",
    "panic_current_month": 3,
    "panic_previous_month": 4,
    "updated_at": "2026-12-08T12:00:00Z"
  }
}
```

Los períodos se calculan en UTC. `weekly_steps` incluye las entradas disponibles
de la semana calendario actual; los días sin entrada pueden omitirse.
`today_steps` es cero si no hay carga de pasos de hoy. Los contadores mensuales
se ajustan al mes actual y al anterior según la última carga de cada métrica.
`updated_at` es la fecha más reciente de pasos, caídas o pánico, en ISO 8601 UTC,
o `null` si no hay datos.

El sedentarismo usa el promedio de las entradas almacenadas de la cola de pasos,
que puede incluir días de la semana anterior. Valores: `Very sedentary`,
`Sedentary`, `Moderate`, `Active`, `Very active` y `No data`.

Sin métricas, no devuelve `{}` sino:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "today_steps": 0,
    "weekly_steps": {},
    "falls_current_month": 0,
    "falls_previous_month": 0,
    "sedentarism_level": "No data",
    "panic_current_month": 0,
    "panic_previous_month": 0,
    "updated_at": null
  }
}
```

Dispositivo u hogar inexistente, sin hogar asignado o usuario ajeno:
HTTP `403`, `op_status: 4`.

### `POST /grandsafelife/api/v1/wristband-add-daily-steps`

Suma pasos al total del día UTC. Exige el vínculo de la pulsera. **Body:**

```json
{"device_id": "band_001", "steps": 25}
```

`steps` es un entero JSON estricto mayor o igual a cero. Es un incremento,
no el total acumulado: repetir el mismo request suma nuevamente los pasos.
No admite campos adicionales ni una fecha elegida por el cliente.

**Respuesta:** éxito común; errores de vínculo según las convenciones generales.

## 7 - Alarms

Las dos rutas requieren pertenecer al hogar del dispositivo, incluidos los
observadores. Dispositivo u hogar inexistente, sin hogar asignado o usuario
ajeno: HTTP `403`, `op_status: 4`.

### `GET /grandsafelife/api/v1/devices/{device_id}/alarms`

Consulta las alarmas. **Body:** no se envía.

**Respuesta:** mapa de alarmas por ID en `resp`, o `{}` si no hay alarmas.

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "alarm_001": {"name": "Medicación", "time_in_minutes": 480, "days": 127, "is_active": true, "state": "pending"}
  }
}
```

### `PUT /grandsafelife/api/v1/devices/{device_id}/alarms`

Reemplaza todas las alarmas. **Body:** mapa por ID de alarma; `{}` elimina todas.

```json
{
  "alarm_001": {"name": "Medicación", "time_in_minutes": 480, "days": 127, "is_active": true, "state": "pending", "created_at": 1786789934000, "updated_at": null}
}
```

Por alarma, se requieren `name` (string no vacío), `time_in_minutes` (entero
entre 0 y 1439), `days` (entero) e `is_active` (booleano). `state`, `created_at`
y `updated_at` son opcionales; las fechas admiten enteros en milisegundos Unix
o `null`. Los campos omitidos opcionales no se agregan al body enviado al
repositorio. No se admiten campos adicionales en una alarma.

`days` representa una máscara de días, pero esta capa no limita su rango.
`state` admite cualquier string; `none`, `pending`, `taken` y `missed` son
valores de uso de la app, no un enum validado por el servidor.

Las alarmas omitidas se eliminan. Se avisa al token del dispositivo por altas,
bajas o cambios de `name`, `time_in_minutes`, `days` o `is_active`; cambiar solo
`state` o fechas no genera aviso. Sin token, o si el envío falla con un error
Firebase/valor controlado, se conserva la actualización.

**Respuesta:** éxito común.

## 8 - Fall detection

### `POST /grandsafelife/api/v1/fall-detection`

Clasifica un evento. Exige el vínculo de la pulsera. **Body** (muestras abreviadas):

```json
{
  "deviceUID": "band_001",
  "coords": {"lat": -34.6037, "long": -58.3816},
  "header": {"fs_acel": 50, "fs_press": 16, "din_range_acel": 8},
  "timeseries": {
    "accelerometer": {"data_acel_x": [815, 954], "data_acel_y": [-2457, 23], "data_acel_z": [3444, 4031]},
    "altitud": {"temp": 27.35, "press": [1009.5696, 1009.5696]}
  }
}
```

`deviceUID` no puede estar vacío ni contener solo espacios. `coords` exige
latitud entre −90 y 90 y longitud entre −180 y 180, ambas finitas.
`header` exige los tres números mostrados. Cada eje del acelerómetro y `press`
es una lista; `temp` admite un número o una lista. Los objetos internos
`header`, `timeseries`, `accelerometer` y `altitud` admiten campos adicionales.

La capa HTTP no valida el contenido de cada lista, sus longitudes ni que las
frecuencias sean positivas: esas comprobaciones dependen del detector.
Los arrays del ejemplo solo ilustran el formato, no un evento válido para inferencia.
En el nivel principal se ignoran `home_id` y `name` por compatibilidad;
cualquier otro campo adicional se rechaza.

Registra la clasificación y, si hay caída, suma la métrica mensual y avisa a
los miembros del hogar con token. El hogar y el nombre salen del dispositivo.

**Respuestas HTTP 200:** todas incluyen `resp.user_ids` con los IDs de todos
los miembros del hogar, no solo quienes recibieron la notificación.

```json
{"op_status": 1, "brief": "Fall detected", "resp": {"user_ids": ["user_001"]}}
```

```json
{"op_status": 2, "brief": "Fall not detected", "resp": {"user_ids": ["user_001"]}}
```

```json
{"op_status": 6, "brief": "Fall detected without notification recipients", "resp": {"user_ids": ["user_001"]}}
```

Si el detector devuelve un código de error, responde HTTP `500`:

```json
{"op_status": 3, "brief": "Processing request failed", "resp": {"error_code": "PROCESSING_ERROR"}}
```

Errores de formato: `422`; autenticación: `401`; vínculo: `403` según las
convenciones generales. Una excepción no controlada del detector no garantiza
el formato anterior de `resp.error_code`.

## 9 - Panic Button

### `POST /grandsafelife/api/v1/panic`

Suma un evento de pánico y avisa a los miembros del hogar con token.
Exige el vínculo de la pulsera. **Body:**

```json
{"deviceUID": "band_001", "coords": {"lat": -34.6037, "long": -58.3816}}
```

`deviceUID` no puede estar vacío ni contener solo espacios. Coordenadas finitas:
latitud entre −90 y 90 y longitud entre −180 y 180. Se ignoran `home_id` y `name`
por compatibilidad; otros campos adicionales se rechazan. El hogar y el nombre
se obtienen del dispositivo guardado.

**Respuestas HTTP 200:** `resp.user_ids` contiene todos los miembros del hogar,
no solo quienes recibieron el aviso. La métrica se incrementa incluso sin tokens.

```json
{"op_status": 8, "brief": "Monitors Notified", "resp": {"user_ids": ["user_001"]}}
```

```json
{"op_status": 9, "brief": "Panic alert without notification recipients", "resp": {"user_ids": ["user_001"]}}
```

Errores de formato: `422`; autenticación: `401`; vínculo: `403` según las
convenciones generales.
