# FCM: Flutter Android + servidor

## Instalación

Creá un proyecto en Firebase Console. Con Firebase CLI instalada, ejecutá desde la app Flutter:

```sh
firebase login
flutter pub add firebase_core firebase_messaging
dart pub global activate flutterfire_cli
flutterfire configure --project=ID_DEL_PROYECTO --platforms=android
```

Esto genera `lib/firebase_options.dart`. Inicializá Firebase en `main.dart`:

```dart
import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'firebase_options.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp(
    options: DefaultFirebaseOptions.currentPlatform,
  );
  runApp(const MyApp());
}
```

## Token y recepción

Luego de inicializar Firebase:

```dart
final messaging = FirebaseMessaging.instance;
await messaging.requestPermission();
final token = await messaging.getToken();
```

El token identifica una instalación, no una sesión. **Enviarlo al servidor o gestor de notificaciones**, asociado al usuario autenticado. Actualizarlo mediante `messaging.onTokenRefresh` y desvincularlo al cerrar sesión. Un usuario puede tener varios tokens.

Con la app abierta, recibir mediante `FirebaseMessaging.onMessage.listen(...)` y mostrar el aviso desde la app. En segundo plano, Android muestra los mensajes que incluyen `notification`. Esto no abre automáticamente una pantalla de alarma.

## Batería baja desde el servidor

`POST /grandsafelife/api/v1/wristband-battery` guarda el nivel recibido y envía
un push al alcanzar o bajar de 30%, 20% y 10%, una vez por umbral. Cada aviso se
habilita nuevamente solo al superar 32%, 22% y 12%, respectivamente; alcanzar
exactamente esos niveles de recarga no lo habilita. Los avisos se envían a los
tokens de los miembros del hogar de la pulsera, siguiendo los destinatarios de
pánico. Se omiten tokens vacíos y duplicados.
El hogar y el nombre se obtienen del dispositivo guardado en el servidor.
El helper común de destinatarios lee `secondary_notifications_config` de cada
usuario: omite quienes tengan `battery: false` para batería baja, `ble: false`
para BLE desconectado o `worn: false` para pulsera quitada. Los campos ausentes
se consideran habilitados. Se omiten usuarios inexistentes y tokens vacíos,
y los tokens se deduplican después de aplicar las preferencias.

El mensaje incluye `notification` con título `Batería {name} baja`, prioridad
Android `normal` y estos campos en `data`: `type: low_battery`, `home_id`,
`deviceUID` y `name`. No requiere coordenadas ni usa el aviso de emergencia.
El cuerpo indica el umbral alcanzado: `La batería de {name} está al {threshold}%
o menos. Recargá la pulsera.` Si un reporte salta varios umbrales, se consume
cada uno y se envía un único aviso, el más crítico. El primer reporte sin estado
previo aplica la misma regla. El mapa `battery_notified_thresholds` del dispositivo
persiste los umbrales consumidos junto al nivel en una transacción de Firestore,
para evitar duplicados entre solicitudes concurrentes y reinicios del servidor.
Sin destinatarios se conserva el nivel, se consumen los umbrales y se responde OK.
El envío FCM ocurre después de la transacción; si falla, el umbral queda consumido
y no se reintenta automáticamente.

## BLE desconectado y pulsera quitada

Los siguientes reportes guardan el estado y envían un push secundario:

| Endpoint | Condición | `data.type` | Título |
| --- | --- | --- | --- |
| `/wristband-ble-status` | `connected: false` | `ble_disconnected` | `BLE desconectado: {name}` |
| `/wristband-state` | `state: "NOT_WORN"` | `wristband_removed` | `Pulsera quitada: {name}` |

Ambos usan los mismos destinatarios y campos `home_id`, `deviceUID` y `name`
que batería baja, con `notification` y prioridad Android `normal`.
Los reportes `connected: true` y `state: "WORN"` solo actualizan el estado.
Cada reporte que cumple la condición genera un aviso, sin limitar repeticiones.
Sin tokens se guarda el estado y se responde OK. El handler secundario de
monitores admite ambos tipos sin cambios en la app.

## Envío desde Java

Usar Firebase Admin SDK en el servidor. En Firebase Console → Configuración del proyecto → Cuentas de servicio, generar una clave privada. Guardarla como `service-account.json`, fuera de Git y de la app.

```java
// Imports de com.google.auth.oauth2, com.google.firebase,
// com.google.firebase.messaging y java.io.FileInputStream.
try (var credentials = new FileInputStream("service-account.json")) {
    FirebaseApp.initializeApp(FirebaseOptions.builder()
        .setCredentials(GoogleCredentials.fromStream(credentials))
        .build());
}

Message message = Message.builder()
    .setToken("TOKEN_DEL_DISPOSITIVO")
    .setNotification(Notification.builder()
        .setTitle("Alerta")
        .setBody("Un familiar necesita ayuda")
        .build())
    .build();

FirebaseMessaging.getInstance().send(message);
```

Para varios usuarios, el servidor obtiene los tokens de sus dispositivos y envía a esos destinatarios; no requiere tópicos.
