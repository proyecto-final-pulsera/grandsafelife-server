# Documentación API REST

La API está alojada en Firebase Cloud Functions, en la función `api`.
URL base a la que se agregan las rutas completas de este documento:

```text
https://us-central1-grand-safe-band.cloudfunctions.net/api
```

Por ejemplo, `GET /grandsafelife/api/v1/users/user_001` se invoca en:

```text
https://us-central1-grand-safe-band.cloudfunctions.net/api/grandsafelife/api/v1/users/user_001
```

## 1 - Listado de endpoints

| CONJUNTO | MÉTODO | URL | DESCRIPCIÓN | App consumidora | Function |
| --- | --- | --- | --- | --- | --- |
| Users | GET | `/grandsafelife/api/v1/users/{user_id}` | Recupera el perfil completo de un usuario por UID. | Monitores | getUserByID |
| Users | GET | `/grandsafelife/api/v1/users/by-email?email={email}` | Recupera el perfil completo de un usuario por email. | Monitores | getUserByEmail |
| Users | POST | `/grandsafelife/api/v1/users` | Crea o reemplaza el documento de un usuario. | Monitores | createUser |
| Users | PATCH | `/grandsafelife/api/v1/users/{user_id}` | Actualiza el perfil y los hogares del usuario afectado. | Monitores | updateUser |
| Users | POST | `/grandsafelife/api/v1/users/{user_id}/notifications_token` | Guarda el token de notificaciones del usuario. | Monitores | setNotificationsToken |
| Users | DELETE | `/grandsafelife/api/v1/users/{user_id}/notifications_token` | Elimina el token de notificaciones del usuario. | Monitores | deleteNotificationsToken |
| Homes | GET | `/grandsafelife/api/v1/homes/{home_id}` | Recupera un hogar accesible por ID. | Monitores | getHomeByID |
| Homes | POST | `/grandsafelife/api/v1/homes` | Crea o reemplaza un documento de hogar. | Monitores | createHome |
| Homes | PATCH | `/grandsafelife/api/v1/homes/{home_id}` | Actualiza parcialmente un hogar. | Monitores | updateHome |
| Homes | DELETE | `/grandsafelife/api/v1/homes/{home_id}` | Elimina el hogar indicado. | Monitores | deleteHome |
| Homes | DELETE | `/grandsafelife/api/v1/homes/{home_id}/members/{user_id}` | Quita a un observador del hogar y elimina su referencia de usuario. | Monitores | removeHomeMember |
| Devices | GET | `/grandsafelife/api/v1/devices/{device_id}` | Recupera un dispositivo accesible por ID. | Monitores | getDeviceByID |
| Devices | POST | `/grandsafelife/api/v1/devices` | Crea o reemplaza un documento de dispositivo. | Anciano | createDevice |
| Devices | PATCH | `/grandsafelife/api/v1/devices/{device_id}/name` | Cambia el nombre del dispositivo. | Monitores | updateDeviceName |
| Devices | PATCH | `/grandsafelife/api/v1/devices/{device_id}/location` | Guarda o borra la ubicación de la pulsera. | Anciano | updateDeviceLocation / clearDeviceLocation |
| Devices | DELETE | `/grandsafelife/api/v1/devices/{device_id}` | Elimina el documento del dispositivo. | Monitores / Anciano | deleteDevice |
| Devices | POST | `/grandsafelife/api/v1/devices/{device_id}/notifications_token` | Registra o reemplaza el token de notificaciones. | Anciano | set_notifications_token |
| Devices | DELETE | `/grandsafelife/api/v1/devices/{device_id}/notifications_token` | Elimina el token de notificaciones. | Anciano | delete_notifications_token |
| Devices | GET | `/grandsafelife/api/v1/users/{owner_id}/devices` | Recupera dispositivos por administrador propietario. | Monitores | queryDevicesByOwner |
| Devices | GET | `/grandsafelife/api/v1/homes/{home_id}/devices` | Recupera dispositivos asociados a un hogar. | Monitores | queryDevicesByHome |
| Devices | GET | `/grandsafelife/api/v1/devices/{device_id}/location` | Recupera la última ubicación de un dispositivo. | Monitores | getLocationByDevice |
| Devices Stats | GET | `/grandsafelife/api/v1/devices/{device_id}/stats` | Recupera el resumen de métricas. | Monitores | getDeviceStats |
| Alarms | GET | `/grandsafelife/api/v1/devices/{device_id}/alarms` | Recupera las alarmas de un dispositivo. | Monitores | getAlarmsByDeviceId |
| Alarms | PUT | `/grandsafelife/api/v1/devices/{device_id}/alarms` | Reemplaza la configuración completa de alarmas. | Monitores | setAlarmsByDeviceId |
| Fall detection | POST | `/grandsafelife/api/v1/fall-detection` | Procesa y devuelve la clasificación. | Anciano | - |
| Panic Button | POST | `/grandsafelife/api/v1/panic` | Envia notificaciones a monitores de que necesita ayuda. | Anciano | - |

## 2 - Tabla de códigos de operación

| OP STATUS | BRIEF | SIGNIFICADO |
| ---: | --- | --- |
| 0 | `Operation completed successfully` | La operación fue atendida correctamente. |
| 1 | `Fall detected` | Caída detectada. |
| 2 | `Fall not detected` | No se detectó una caída. |
| 3 | `Processing request failed` | Fallo de procesamiento. |
| 4 | `Insufficient permissions` | Permisos insuficientes. |
| 5 | `Unauthorized access` | Fallo de autenticación. |
| 6 | `Fall detected without notification recipients` | Caída detectada sin destinatarios. |
| 7 | `User not registered` | Usuario no registrado. |
| 8 | `Monitors Notified` | Aviso de pánico enviado. |
| 9 | `Panic alert without notification recipients` | Alerta de pánico sin destinatarios. |
| 10 | `Device link lost` | Se perdió el vínculo de la pulsera (`DEVICE_LINK_LOST`). |

## 3 - Convenciones generales

Todos los endpoints documentados requieren este header:

```http
Authorization: Bearer <firebase_id_token>
```

El token de Firebase identifica al usuario por su UID. Los permisos se evalúan
según la operación y el hogar asociado al recurso.

Las respuestas de las operaciones reportan:

- `op_status`
- `brief`
- `resp` (cuando corresponde)

La capa HTTP valida los bodies, parámetros y headers según las reglas de cada endpoint, utilizando Pydantic para los modelos.  Si un request no cumple esas reglas, responde con HTTP `422 Unprocessable Entity` y una lista de errores en `detail`, sin ejecutar la operación.

### Redirecciones

Las rutas se invocan sin barra final. Si se agrega una barra y existe la ruta sin ella, la API responde con `307 Temporary Redirect`, cuerpo vacío y el encabezado `Location` con la URL de destino, conservando el query string.

El cliente debe seguir `Location` conservando el método HTTP y el body original; no debe intentar interpretar la respuesta 307 como JSON. Para la misma API, debe conservar también el encabezado `Authorization`. Si la biblioteca HTTP no sigue redirecciones automáticamente, hay que habilitarlo o repetir la petición en la URL indicada. Usar directamente las rutas sin barra final evita este paso.

En el despliegue, el alojamiento puede agregar `Content-Type: text/html` a esa respuesta vacía; no significa que haya un documento HTML que procesar.

## 4 - Endpoints "Users"

### `GET /grandsafelife/api/v1/users/{user_id}`

- Descripción: recupera el perfil completo del usuario identificado por `user_id`, incluidos sus hogares y roles.
- Parámetro: `user_id` es el UID del usuario consultado.
- Body: no aplica.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "id": "user_002",
    "name": "María Gómez",
    "notifications_token": "<token>",
    "email": "maria.gomez@example.com",
    "avatar": "https://example.com/avatars/user_002.png",
    "created_at": 1783700000000,
    "updated_at": 1783882718000,
    "homes": {
      "home_id_001": {
        "home_name": "Residencia Principal",
        "role": "admin"
      },
      "home_id_002": {
        "home_name": "Casa de Campo",
        "role": "pending"
      }
    }
  }
}
```

`id` coincide con el `user_id` solicitado. `created_at` y `updated_at` son
enteros en milisegundos desde Unix epoch. `avatar` puede ser `null`.
`homes` es un objeto indexado por ID de hogar; si el usuario no tiene hogares,
se devuelve `{}`. Si el usuario no existe, `resp` es `null`.

### `GET /grandsafelife/api/v1/users/by-email?email={email}`

- Descripción: recupera el perfil completo del usuario identificado por `email`, incluidos sus hogares y roles.
- Parámetro: `email` se envía como query parameter.
- Body: no aplica.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "id": "user_002",
    "name": "María Gómez",
    "email": "maria.gomez@example.com",
    "avatar": "https://example.com/avatars/user_002.png",
    "created_at": 1783700000000,
    "updated_at": 1783882718000,
    "homes": {
      "home_id_001": {
        "home_name": "Residencia Principal",
        "role": "admin"
      },
      "home_id_002": {
        "home_name": "Casa de Campo",
        "role": "pending"
      }
    }
  }
}
```

`id` es el UID del usuario encontrado; `email` coincide con el email consultado. `created_at` y `updated_at` son
enteros en milisegundos desde Unix epoch. `avatar` puede ser `null`.
`homes` es un objeto indexado por ID de hogar; si el usuario no tiene hogares,
se devuelve `{}`. Si no se encuentra el usuario, `resp` es `null`.

### `POST /grandsafelife/api/v1/users`

- Descripción: crea un documento de usuario o reemplaza por completo el del ID indicado.
- Function: `createUser(data, id: ...)`.
- El servidor agrega `secondary_notifications_config` con `battery`, `worn` y
  `ble` en `true` a los datos enviados al repositorio al crear el usuario.

Body:

```json
{
  "user_id": "firebase_uid_001",
  "data": {
    "id": "firebase_uid_001",
    "name": "Juan Pérez",
    "email": "juan.perez@example.com",
    "avatar": null,
    "homes": {
      "home_id_001": {"home_name": "Casa", "role": "admin"}
    }
  }
}
```

`user_id` corresponde al argumento opcional `id` del datasource. Con un ID no
vacío, el servidor crea o reemplaza ese documento completo (`set`, sin
merge). Si no se indica, crea un documento con ID generado (`add`).
Flutter omite `user_id` si su argumento es `null` o vacío. El Bearer identifica
al solicitante para validar permisos; no sustituye al ID solicitado.

`data` contiene todos los campos recibidos por el datasource, incluidos `homes`,
campos adicionales y valores nulos. Un `id` o `user_id` dentro de `data` es un
campo del documento, no el selector de su ruta. No se inicializa `homes` vacío
si el cliente envía otro valor. El objeto `data` puede estar vacío.

Flutter omite `created_at` y `updated_at`: el servidor genera ambas fechas
actuales al crear y al reemplazar, sobrescribiendo cualquier valor previo.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {"user_id": "firebase_uid_001"}
}
```

Flutter retorna el string `resp.user_id`.

### `PATCH /grandsafelife/api/v1/users/{user_id}`

- Descripción: actualiza parcialmente el perfil y los hogares del usuario identificado por `user_id`.
- Parámetro: `user_id` es el UID del usuario cuyo perfil se modifica. Puede ser el usuario de la sesión o un tercero, por ejemplo el invitado al agregarlo a un hogar o el miembro al desvincularlo.
- El token Bearer identifica a quien realiza la solicitud; `user_id` identifica a quien recibe el cambio. Ambos pueden ser distintos.
- Cada request modifica un solo usuario. `homes` contiene los hogares de ese usuario, no una lista de usuarios invitados. La eliminación global de un hogar también limpia estas referencias desde el repositorio de hogares.

Body de ejemplo:

```json
{
  "name": "Juan P. Pérez",
  "avatar": null,
  "homes": {
    "home_id_001": {"home_name": "Residencia Principal", "role": "admin"}
  }
}
```

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully"
}
```

El body contiene todos los campos recibidos por `updateUser`, incluidos `id`,
campos adicionales, mapas, listas y valores `null`. No se limita a los campos
del perfil. `id` dentro del body es un dato del documento: el usuario destino
se determina exclusivamente por la ruta.

Los campos omitidos se conservan. `homes` reemplaza el mapa completo y `{}` lo
vacía; `homes.home_id_001.role` actualiza solamente esa ruta. Un valor `null`
se guarda como tal, no elimina el campo. El servidor aplica `update`
al documento existente y devolver un error si no existe.

Flutter omite `updated_at`, que el servidor genera en cada actualización.
`created_at` se conserva si no se envía; si viene como `Timestamp`, Flutter lo
envía en milisegundos Unix y el servidor lo convierte al guardar la fecha.
No se regenera automáticamente la fecha de creación.

### `POST /grandsafelife/api/v1/users/{user_id}/notifications_token`

- Descripción: agrega o reemplaza únicamente `notifications_token` en `users/{user_id}`.
- Parámetro: `user_id` es el UID del usuario cuyo token se guarda.
- Header: `Authorization: Bearer <firebase_id_token>`.
- La autenticación es obligatoria.

Body:

```json
{
  "token": "token_de_notificaciones_del_dispositivo"
}
```

`token` es un string obligatorio, no vacío ni compuesto únicamente por espacios.
Se guarda exactamente como se recibe. No se admiten campos adicionales ni `null`.

- Un body inválido devuelve HTTP `422`
- una autenticación inválida devuelve HTTP `401`.

Response (HTTP `200`):

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully"
}
```

El documento debe existir: se utiliza `update`, sin crear usuarios nuevos.
Los demás campos, incluido `updated_at`, se conservan. Cada llamada reemplaza
el token anterior; este campo almacena un solo token por usuario.

### `DELETE /grandsafelife/api/v1/users/{user_id}/notifications_token`

- Descripción: elimina directamente el campo `notifications_token` de `users/{user_id}`.
- Parámetro: `user_id` es el UID del usuario cuyo token se desregistra.
- Header: `Authorization: Bearer <firebase_id_token>`.
- Body: no aplica. No se envía ni se compara el token anterior.
- La autenticación es obligatoria.

Los demás campos, incluido `updated_at`, se conservan. El documento del usuario debe existir; si el campo ya no existe, la operación devuelve igualmente éxito.
Una autenticación inválida devuelve HTTP `401`.

Response (HTTP `200`):

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully"
}
```

### `GET` y `POST /grandsafelife/api/v1/users/{user_id}/secondary_notifications_config`

- Header: `Authorization: Bearer <firebase_id_token>`.
- Solo permite el propio UID autenticado: token inválido devuelve `401` y otro UID devuelve `403`.
- Guarda las preferencias como mapa `secondary_notifications_config` en `users/{user_id}`.
- `GET` no recibe body y lee la configuración guardada mediante `get_user_by_id`.
  Los campos ausentes se consideran habilitados, sin escribir valores durante la consulta.
- `POST` exige los tres booleanos JSON, rechaza campos adicionales y devuelve el JSON validado.
  Usa `update_user` para guardar únicamente ese mapa; el repositorio actualiza también `updated_at`.
  Un formato inválido devuelve `422`. Un GET posterior devuelve los valores guardados.
- Si el usuario no existe, ambos devuelven `404` con `op_status: 7`.
- Al enviar un aviso secundario se consulta este mapa para cada miembro del hogar:
  batería baja usa `battery`, BLE desconectado usa `ble` y pulsera quitada usa `worn`.
  Un valor `false` excluye al destinatario de ese tipo de aviso; los campos ausentes
  se consideran habilitados. Estas preferencias no afectan a pánico ni detección de caídas.

Body de ejemplo para POST:

```json
{"battery": true, "worn": false, "ble": true}
```

Response de POST (HTTP `200`):

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {"battery": true, "worn": false, "ble": true}
}
```

## 5 - Endpoints "Homes"

### `GET /grandsafelife/api/v1/homes/{home_id}`

- Descripción: recupera el hogar si el usuario autenticado posee acceso.
- Body: no aplica.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "name": "Residencia Principal",
    "created_at": 1783882718000,
    "updated_at": 1783882718000,
    "members": {
      "user_id_001": {
        "email": "juan.perez@example.com",
        "role": "admin"
      },
      "user_id_002": {
        "email": "maria.gomez@example.com",
        "role": "observer"
      }
    }
  }
}
```

`created_at` y `updated_at` son enteros en milisegundos Unix. Flutter los convierte
a `Timestamp` conservando su valor y agrega `id` desde la ruta. Si el hogar no existe, `resp` es `null`. Los UID de
`members` identifican a los integrantes del hogar; los del ejemplo son ficticios.

### `POST /grandsafelife/api/v1/homes`

- Descripción: crea o reemplaza el documento completo de un hogar.

Body:

```json
{
  "home_id": "home_id_001",
  "data": {
    "name": "Residencia Principal",
    "members": {
      "user_id_001": {"email": "juan.perez@example.com", "role": "admin"}
    }
  }
}
```

`home_id` corresponde al argumento opcional `id` de `createHome`. Flutter lo
omite cuando es nulo o vacío. Con ID, el servidor ejecuta `set(data)`
sin merge: crear o reemplazar todo el documento. Sin ID, ejecuta `add(data)`
y devolver el ID generado. Un campo `id` o `home_id` dentro de `data` es un dato
del documento y no selecciona su ruta.

`data` conserva todos los campos recibidos, incluidos mapas, campos adicionales
y valores nulos; puede ser `{}`. Flutter omite `created_at` y `updated_at` porque
el servidor genera ambas fechas actuales, tanto al crear como al reemplazar.
La app incluye al creador en `members` con el rol `admin` y actualiza
`user.homes` por separado. Si el ID ya existe, solo un administrador del hogar
puede reemplazarlo. Un usuario sin ese rol recibe HTTP `403`.

Response:

```json
{"op_status": 0, "brief": "Operation completed successfully", "resp": "home_id_001"}
```

Flutter retorna el ID recibido.

### `PATCH /grandsafelife/api/v1/homes/{home_id}`

- Descripción: actualiza parcialmente los campos editables de un hogar. Requiere rol `admin` en ese hogar. Si el hogar no existe o el usuario carece de ese rol, devuelve HTTP `403`.

Body de ejemplo:

```json
{
  "name": "Nuevo nombre de la residencia"
}
```

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully"
}
```

El body conserva todos los campos recibidos por `updateHome`, incluidos `id`,
campos adicionales, valores nulos y rutas con puntos como `members.user_id_001.role`.
El hogar destino se determina por la ruta, no por un campo `id` dentro del body.
Los campos omitidos se conservan. Un mapa `members` reemplaza ese campo completo;
`{}` lo vacía y una ruta con puntos modifica solo el campo indicado.

Flutter omite `updated_at`, que genera el servidor en cada actualización.
Si se recibe `created_at` como `Timestamp`, se envía en milisegundos Unix para
convertirlo al persistir; si se omite, se conserva. El servidor aplica
`homes.doc(home_id).update(data)`.

### `DELETE /grandsafelife/api/v1/homes/{home_id}`

- Descripción: elimina el hogar indicado y su referencia en `users/{user_id}/homes` para todos sus miembros. El servidor elimina los documentos de las pulseras asociadas. Para los demás dispositivos, quita `home_id` y actualiza `updated_at`.
- Body: no aplica.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully"
}
```

El repositorio elimina `homes[home_id]` del mapa de hogares de cada usuario listado
en `members`, conservando sus otros hogares. Omite usuarios que ya no existen.
Los cambios del hogar, sus miembros y sus dispositivos se confirman en un mismo
lote de Firestore. La ruta exige rol
`admin` y devuelve HTTP `403` si el hogar no existe o el usuario carece de ese
rol. Las subcolecciones no se eliminan.

### `DELETE /grandsafelife/api/v1/homes/{home_id}/members/{user_id}`

Permite que un observador abandone el hogar o que un administrador del hogar
lo expulse. La ruta elimina `members[user_id]` de `homes/{home_id}` y
`homes[home_id]` de `users/{user_id}` en un mismo lote de Firestore. Los demás
hogares y miembros se conservan.

Se envía sin cuerpo. Devuelve HTTP `200` con `op_status: 0` al completar la
operación, `401` si falla la autenticación y `403` si el hogar no existe, si
el usuario no está autorizado o si el miembro objetivo es administrador.

## 6 - Endpoints "Devices"

### Conectividad del dispositivo

`POST /grandsafelife/api/v1/wristband-state` informa únicamente si está puesta:
`{"device_id": "pulsera-id", "state": "WORN"}` guarda `is_worn: true` en el
documento del dispositivo; `NOT_WORN` guarda `is_worn: false`. No modifica
`ble_connected`, `app_keep_alive` ni el cálculo de `is_active`.
Solo acepta `WORN` y `NOT_WORN`; otros valores retornan HTTP 422.

Ambos POST requieren `Authorization: Bearer <firebase_id_token>` y que el usuario
sea propietario del dispositivo y administrador de su hogar.

- `POST /grandsafelife/api/v1/wristband-app-keep-alive`
  (`keep_alive_wristband_app`): body `{"device_id": "pulsera-id"}`. Guarda
  `app_keep_alive` en `devices/<device_id>` como **Timestamp de Firestore**,
  generado por el servidor. No recibe fecha del teléfono ni modifica BLE.
- `POST /grandsafelife/api/v1/wristband-ble-status` (`set_ble_status`): body
  `{"device_id": "pulsera-id", "connected": true}`. Guarda el booleano
  `ble_connected`; acepta únicamente `true` o `false`. No renueva el keep alive.

Ambos responden `{"op_status": 0, "brief": "Operation completed successfully"}`.

El keep alive tiene una vigencia de **15 minutos**.
En las consultas de dispositivos por ID, hogar o propietario, para `type: "pulsera"`,
`is_active` se calcula como **keep alive con antigüedad menor a 15 minutos
AND `ble_connected == true`**. Sin cualquiera de estos datos retorna `false`.
El cálculo se hace en cada consulta, sin actualizar el `is_active` almacenado.
Los hubs conservan su comportamiento anterior. En JSON `app_keep_alive` se expresa
en milisegundos Unix, mientras que en Firestore permanece como Timestamp.

### Validación del vínculo de la pulsera

Se aplica al reportar keep-alive, conexión BLE, batería, estado de uso, pasos,
ubicación, token de notificaciones, caídas y pánico. El servidor usa `owner_id`
y `home_id` del dispositivo guardado en Firestore.

| HTTP | OP STATUS | Cuándo se devuelve |
| ---: | ---: | --- |
| 401 | 5 | Falla la autenticación del usuario. |
| 403 | 10 | El dispositivo no existe, el UID autenticado difiere de `owner_id` o el dispositivo no tiene un hogar válido. |
| 403 | 4 | El titular carece del rol `admin` en su hogar. |

Las fechas se expresan en milisegundos Unix. Flutter las convierte a `Timestamp`.
Los tipos son `hub` y `pulsera`; para hubs sin batería se utiliza -1.

### `GET /grandsafelife/api/v1/devices/{device_id}`

- Descripción: recupera un dispositivo si el solicitante tiene acceso al hogar asociado.
- Body: no aplica.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "id": "dev_a81f23",
    "created_at": 1786789934000,
    "updated_at": 1788286907000,
    "home_id": "home_7f3a92",
    "owner_id": "user_admin_001",
    "is_active": true,
    "type": "pulsera",
    "battery": 87,
    "name": "Sensor Living",
    "connection_by": "hub_001",
    "coords": {
      "lat": -34.6037,
      "long": -58.3816
    }
  }
}
```

Si el documento no existe, la respuesta exitosa contiene `"resp": null` y Flutter
retorna `null`. Un documento existente vacío se representa como `{}` y Flutter
agrega su `id`. Se conservan todos los campos; las fechas presentes se convierten
a `Timestamp`, sin inventar fechas para documentos que no las tengan.

### `POST /grandsafelife/api/v1/devices`

- Descripción: crea un documento o reemplaza completamente el del ID indicado.
- La app de la pulsera usa `createDevice` para el alta y la reasociación.

Body de ejemplo:

```json
{
  "device_id": "dev_a81f23",
  "data": {
    "id": "dev_a81f23",
    "name": "Pulsera",
    "type": "pulsera",
    "home_id": "home_7f3a92",
    "owner_id": "user_admin_001",
    "connection_by": "",
    "battery": 80,
    "is_active": true,
    "coords": {"lat": -34.6037, "long": -58.3816}
  }
}
```

`device_id` selecciona el documento. La app envía el ID de la pulsera. Si se
omite el campo, el servidor genera un ID. Los campos dentro de `data`, incluido
un eventual `id`, se guardan como datos del documento. `data` admite mapas,
listas, campos adicionales y valores nulos.

El usuario debe ser administrador del hogar indicado en `data.home_id`. Si el
`device_id` ya existe, también debe administrar el hogar actual del dispositivo.
Si no cumple esos requisitos, recibe HTTP `403`. Un alta con el mismo ID
reemplaza el registro anterior y lo asocia al hogar indicado en la misma
escritura. Para registrar varias pulseras
en un mismo hogar, cada una debe tener un `device_id` distinto. La telemetría y
la gestión del token requieren que `owner_id` coincida con el UID autenticado.

El servidor genera `created_at` y `updated_at` al crear y al reemplazar.
Flutter omite esas dos fechas del request.

Response:

```json
{"op_status": 0, "brief": "Operation completed successfully", "resp": "dev_a81f23"}
```

### `PATCH /grandsafelife/api/v1/devices/{device_id}/name`

Cambia solo `name`. Requiere rol `admin` en el hogar actual del dispositivo.
Si el dispositivo no existe o falta el rol, devuelve HTTP `403` con `op_status: 4`.
El nombre debe contener al menos un carácter distinto de un espacio.

```json
{"name": "Sensor Dormitorio"}
```

### `PATCH /grandsafelife/api/v1/devices/{device_id}/location`

Guarda las coordenadas de la pulsera. La latitud admite valores de −90 a 90 y
la longitud, de −180 a 180. Usa la [validación del vínculo](#validación-del-vínculo-de-la-pulsera).

```json
{"coords": {"lat": -34.6037, "long": -58.3816}}
```

Para borrar la ubicación, enviar `{"coords": null}`. El servidor guarda `lat` y
`long` con valor `null`.

Las dos rutas devuelven HTTP `200` con `op_status: 0` y actualizan `updated_at`.
Un `PATCH` directo a `/devices/{device_id}` devuelve HTTP `405`.

### `DELETE /grandsafelife/api/v1/devices/{device_id}`

- Descripción: elimina el documento del dispositivo, como `doc(id).delete()`.
- Function: `deleteDevice`.
- Body: no aplica.

Response:

```json
{"op_status": 0, "brief": "Operation completed successfully"}
```

Requiere rol `admin` en el hogar registrado en el dispositivo. Si el dispositivo
no existe o el usuario carece de ese rol, devuelve HTTP `403`. El borrado se
limita al documento del dispositivo y conserva el hogar y las subcolecciones.

### `POST` y `DELETE /grandsafelife/api/v1/devices/{device_id}/notifications_token`

- `POST` registra o reemplaza el token con el cuerpo `{"token": "<token>"}`.
- `DELETE` elimina el campo `notifications_token` y se envía sin cuerpo.
- Ambas rutas usan la [validación del vínculo](#validación-del-vínculo-de-la-pulsera). Devuelven HTTP `200` al completar la operación.

### `GET /grandsafelife/api/v1/users/{owner_id}/devices`

- Descripción: recupera todos los documentos cuyo `owner_id` coincide con el indicado, incluidos hubs.
- Body: no aplica.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "dev_a81f23": {
      "created_at": 1786789934000,
      "updated_at": 1788286907000,
      "home_id": "home_7f3a92",
      "owner_id": "user_admin_001",
      "is_active": true,
      "type": "pulsera",
      "battery": 87,
      "name": "Sensor Living",
      "connection_by": "hub_001",
      "coords": {
        "lat": -34.6037,
        "long": -58.3816
      }
    }
  }
}
```

El resultado es un objeto indexado por ID. Si no hay dispositivos accesibles,
`resp` es `{}`.

### `GET /grandsafelife/api/v1/homes/{home_id}/devices`

- Descripción: recupera los dispositivos monitoreados asociados a un hogar.
- Body: no aplica.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "dev_a81f23": {
      "created_at": 1786789934000,
      "updated_at": 1788286907000,
      "home_id": "home_7f3a92",
      "owner_id": "user_admin_001",
      "is_active": true,
      "type": "pulsera",
      "battery": 87,
      "name": "Sensor Living",
      "connection_by": "hub_001",
      "coords": {
        "lat": -34.6037,
        "long": -58.3816
      }
    },
    "dev_b42c91": {
      "created_at": 1785247863000,
      "updated_at": 1788285492000,
      "home_id": "home_7f3a92",
      "owner_id": "user_admin_001",
      "is_active": true,
      "type": "hub",
      "battery": -1,
      "name": "Hub Entrada",
      "connection_by": "hub_001",
      "coords": {
        "lat": -34.6032,
        "long": -58.3809
      }
    },
    "dev_c73e15": {
      "created_at": 1785663927000,
      "updated_at": 1788285931000,
      "home_id": "home_7f3a92",
      "owner_id": "user_admin_001",
      "is_active": false,
      "type": "pulsera",
      "battery": 31,
      "name": "Sensor Dormitorio",
      "connection_by": "",
      "coords": {
        "lat": -34.6041,
        "long": -58.3824
      }
    }
  }
}
```

Los hubs se incluyen, como en la consulta original de Firestore. Si el hogar no tiene dispositivos,
`resp` es `{}`.

### `GET /grandsafelife/api/v1/devices/{device_id}/location`

- Descripción: recupera la última ubicación GPS reportada por el dispositivo. Está disponible para los miembros de su hogar, incluidos los observadores. Devuelve HTTP `403` si el dispositivo no tiene un hogar válido o el usuario no pertenece a él.
- Body: no aplica.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "lat": -34.6037,
    "long": -58.3816
  }
}
```

La respuesta de ubicación usa `lat` y `long` numéricos. El datasource convierte
`long` a `lng` para el mapa de Flutter, conservando los valores recibidos.

## 7 - Endpoints "Devices Stats"

### `GET /grandsafelife/api/v1/devices/<device_id>/stats`

Requiere `Authorization: Bearer <ID token>`. El usuario debe pertenecer al hogar
asignado al dispositivo; puede ser su administrador o un monitor del hogar.
Token inválido: HTTP 401, `API_OP_UNAUTHORIZED`. Dispositivo inexistente, sin hogar
o usuario ajeno al hogar: HTTP 403, `API_OP_FORBIDDEN`.

El repositorio lee el campo `stats` del documento `devices/<device_id>`. Las verificaciones de acceso también leen el
dispositivo y su hogar. No consulta los documentos diarios ni los agregados antiguos.

Los contadores y cada valor de `weekly_steps` son enteros no negativos. Las claves
de los días se guardan en inglés; el monitor los muestra de lunes a domingo.

```json
{
  "today_steps": 123,
  "weekly_steps": {
    "monday": 100,
    "tuesday": 200,
    "wednesday": 150,
    "thursday": 300,
    "friday": 123,
    "saturday": 0,
    "sunday": 0
  },
  "falls_current_month": 1,
  "falls_previous_month": 2,
  "sedentarism_level": "Moderate",
  "panic_current_month": 3,
  "panic_previous_month": 4,
  "updated_at": "2026-11-13T00:56:36Z"
}
```

`today_steps` corresponde a hoy; `weekly_steps` a la semana calendario actual.
Los días futuros permanecen en cero. Los campos `current_month` corresponden al
mes calendario actual hasta hoy; `previous_month` al mes calendario anterior completo.

Valores de `sedentarism_level`: `Very active`, `Active`, `Moderate`, `Sedentary`,
`Very sedentary`. No se deriva de porcentajes fijos en la app.

#### Respuesta

`{"op_status": 0, "brief": "Operation completed successfully", "resp": {...}}`
`resp` contiene el documento más su `id` (`summary`).

`updated_at` indica la última actualización del resumen. Se almacena como Timestamp
y se devuelve como ISO 8601 UTC. Permite identificar el período de los datos;
para distinguir meses se comparan año y mes usando la misma zona horaria.
Un documento inexistente devuelve `resp: {}`.

## 8 - Endpoints "Alarms"

Tanto el `GET` como el `PUT` están disponibles para los miembros del hogar del
dispositivo, incluidos los observadores. Si el dispositivo no tiene un hogar
válido o el usuario no pertenece a él, devuelven HTTP `403`. El `PUT` envía los
avisos de altas, cambios y bajas al token FCM registrado en ese dispositivo.

Las alarmas se representan como un objeto cuyas claves son sus IDs.
`created_at` y `updated_at` son enteros en milisegundos Unix.

### `GET /grandsafelife/api/v1/devices/{device_id}/alarms`

- Descripción: recupera todas las alarmas configuradas para un dispositivo.
- Body: no aplica.

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully",
  "resp": {
    "alarm_abc_123": {
      "name": "Ibuprofeno 400mg",
      "time_in_minutes": 480,
      "days": 127,
      "is_active": true,
      "state": "taken",
      "created_at": 1786789934000,
      "updated_at": 1788286907000
    },
    "alarm_def_456": {
      "name": "Losartán 50mg",
      "time_in_minutes": 1200,
      "days": 127,
      "is_active": true,
      "state": "pending",
      "created_at": 1786352400000,
      "updated_at": 1788220800000
    }
  }
}
```

`time_in_minutes` representa minutos desde la medianoche. `days` es una máscara
de bits para los días de la semana. `state` puede ser `none`, `pending`, `taken`
o `missed`. Si el dispositivo no tiene alarmas, `resp` es `{}`.

### `PUT /grandsafelife/api/v1/devices/{device_id}/alarms`

- Descripción: reemplaza el mapa completo de alarmas del dispositivo.

Body:

```json
{
  "alarm_abc_123": {
    "name": "Ibuprofeno 400mg",
    "time_in_minutes": 480,
    "days": 127,
    "is_active": true,
    "state": "taken",
    "created_at": 1786789934000,
    "updated_at": 1788286907000
  },
  "alarm_def_456": {
    "name": "Losartán 50mg",
    "time_in_minutes": 1200,
    "days": 127,
    "is_active": true,
    "state": "pending",
    "created_at": 1786352400000,
    "updated_at": 1788220800000
  }
}
```

Response:

```json
{
  "op_status": 0,
  "brief": "Operation completed successfully"
}
```

Las claves omitidas se consideran eliminadas y un body `{}` elimina todas las
alarmas. `state`, `created_at` y `updated_at` son opcionales y se conservan
cuando se envían; las fechas también admiten `null`. El horario debe estar
entre `0` y `1439` minutos.

## 9 - Endpoints "Fall detection"

### `POST /grandsafelife/api/v1/fall-detection`

Procesa un evento con el modelo de detección de caídas y, si detecta una caída,
notifica a los miembros del hogar con token registrado. Requiere
`Content-Type: application/json` y un Bearer válido del usuario que sea dueño
de la pulsera y administrador de su hogar registrado.

Body (arrays abreviados; enviar todas las muestras en un único request):

```json
{
  "deviceUID": "pulsera01",
  "coords": {"lat": -34.6037, "long": -58.3816},
  "header": {
    "fs_acel": 50,
    "fs_press": 16,
    "din_range_acel": 8
  },
  "timeseries": {
    "accelerometer": {
      "data_acel_x": [815, 954],
      "data_acel_y": [-2457, 23],
      "data_acel_z": [3444, 4031]
    },
    "altitud": {
      "temp": 27.35,
      "press": [1009.5696, 1009.5696]
    }
  }
}
```

- `deviceUID`: ID del dispositivo registrado. El servidor usa su hogar para validar el rol y elegir destinatarios. Para el aviso usa el nombre guardado o, si está vacío, el ID.
- `coords`: ubicación del evento, enviada por la app como `lat` y `long` numéricos.
- `header`: frecuencias de muestreo y rango dinámico del acelerómetro.
- `timeseries`: tres ejes de aceleración de igual longitud, temperatura escalar y muestras de presión.

Compatibilidad con versiones anteriores. Si la app envía `home_id` o `name`, el servidor ignora esos campos.

Respuesta HTTP 200:

```json
{
  "op_status": 1,
  "brief": "Fall detected",
  "resp": {"user_ids": ["user_001"]}
}
```

Resultados: 
- `1` caída
- `2` no caída
- `6` caída sin destinatarios de notificación.

Errores HTTP:
- `422` por formato inválido
- `401` por autenticación
- `403` con `op_status: 10` si se perdió el vínculo o `op_status: 4` si el titular carece del rol `admin`.
- `500` con `op_status: 3` y `resp.error_code` si falla el detector.

## 10 - Endpoints "Panic Button"

### `POST /grandsafelife/api/v1/panic`

Notifica a los miembros del hogar con token registrado que la persona
monitoreada necesita ayuda. Requiere `Content-Type: application/json` y un
Bearer válido del usuario que sea dueño de la pulsera y administrador de su
hogar registrado.

Body:

```json
{
  "deviceUID": "pulsera01",
  "coords": {"lat": -34.6037, "long": -58.3816}
}
```

- `deviceUID`: ID del dispositivo registrado. El servidor usa su hogar para validar el rol y elegir destinatarios. Para el aviso usa el nombre guardado o, si está vacío, el ID.
- `coords`: ubicación del evento, enviada por la app como `lat` y `long` numéricos.

Compatibilidad con versiones anteriores. Si la app envía `home_id` o `name`, el servidor ignora esos campos.

Respuesta HTTP 200:

```json
{
  "op_status": 8,
  "brief": "Monitors Notified",
  "resp": {"user_ids": ["user_001"]}
}
```

Resultados:
- `8` aviso enviado.
- `9` alerta de pánico sin destinatarios de notificación.

Errores HTTP:
- `422` por formato inválido
- `401` por autenticación
- `403` con `op_status: 10` si se perdió el vínculo o `op_status: 4` si el titular carece del rol `admin`.
