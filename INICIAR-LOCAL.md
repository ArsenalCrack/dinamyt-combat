# DINAMYT — Versión LOCAL (servidor en tu PC, sin internet)

Esta copia corre **todo desde un solo PC**. Los jueces, la mesa y las pantallas
se conectan por **red local (LAN)** a este computador. **No usa internet ni la
nube** durante el evento.

- **Frontend** (lo que ve la gente): `http://IP-DEL-PC:3000`
- **Backend** (API + tiempo real): `http://IP-DEL-PC:5000`
- **Base de datos:** SQLite local, en `backend/instance/`. Se crea sola.
- **Usuario admin inicial:** lo que pongas en `backend/.env` — `ADMIN_EMAIL`
  (por defecto `admin@dinamyt.org`) y `ADMIN_PASSWORD`, que **no tiene valor por
  defecto a propósito**: sin ella el seed no crea el admin y no puedes entrar.
  Pásale 12 caracteres o más. **Ponlas antes del primer arranque**, que es
  cuando se crea.

---

## 0) El campeonato corre AQUÍ desde el minuto uno

La VPS es donde los maestros inscriben antes y donde el público ve los
resultados después. **Durante el evento puede estar apagada y a nadie le
importa.** El local no es el plan B: es el plan A.

> ⛔ **No se puede empezar en la VPS y pasarse a local a mitad.** El paquete no
> lleva los combates (`combates` y `eventos_combate` no viajan), el estado vivo
> del tatami es un JSON en el servidor (`_persistir_estados()`), fuera de la base
> y del paquete, y sin internet ni siquiera se puede exportar: la exportación es
> una llamada a la VPS.

| Se cae… | Durante el evento | Qué haces |
|---|---|---|
| El internet del polideportivo | Nada: la red del evento es un router sin internet | Nada |
| La VPS entera | Nada, si ya importaste el paquete (§2.1) | Nada. Los resultados suben cuando vuelva (§7.2) |
| La luz | Se apagan el PC y el router | UPS. Al volver, la base está donde estaba: se respalda sola cada 10 min (§7.1) |
| El PC del evento | Ahí sí para el evento | Segundo portátil con la copia de `backend/instance/` y **la misma IP** en el router |
| El router | Los celulares pierden la conexión | Router de repuesto, o el hotspot del celular como parche para 8 equipos |
| **Te olvidaste de bajar el paquete y la VPS está caída** | **No hay evento** | Nada. Por eso §2.1 se hace varias veces |

La última fila es el único fallo sin marcha atrás, y el único que depende de
que alguien se acuerde.

### Antes: el simulacro (una semana antes) y la lista de material

1. Baja el paquete (§2.1) aunque las inscripciones no estén completas, e
   impórtalo en este PC.
2. **Desconecta el PC de internet** y arranca (`INICIAR.bat`).
3. Con dos celulares en el router: entra como juez con el QR de un tatami,
   **corre una llave entera** y mira que salgan los resultados.
4. Apaga el PC del botón y vuelve a encenderlo: la base tiene que seguir ahí.

Si alguno falla, hay una semana para arreglarlo — que es para lo que sirve.

| Material | Por qué |
|---|---|
| Router WiFi propio y cable Ethernet PC ↔ router | §1 |
| IP fija del PC en el router (reserva DHCP) | Si la IP cambia a media mañana, 30 celulares pierden el servidor |
| UPS para el PC y el router | Convierte un corte de luz en un parpadeo |
| Portátil de respaldo, apagado, con esta copia instalada | Solo uno encendido a la vez: dos servidores en la misma red son dos verdades |
| Dos memorias USB con el paquete, y otra copia en el celular | La tercera copia es la que salva |
| La IP del PC escrita grande en un papel | Por si falla todo lo demás |

**Cada descanso**, copia `backend/instance/` a la memoria USB. **Al terminar**,
esa carpeta va a dos sitios distintos: es la única copia de cómo se puntuó cada
combate y de quién se inscribió en la puerta (esas altas no suben solas a la VPS).

---

## 1) La red: cómo conectar ~30 dispositivos (IMPORTANTE)

**No uses el "Zona con cobertura" (hotspot) de Windows para 30 equipos.** Windows
lo limita a **8 dispositivos** y la antena del PC no da abasto haciendo de router
y servidor a la vez.

**Usa un router WiFi dedicado** (NO necesita internet, solo reparte la red):

```
[ Router WiFi ] --cable de red (Ethernet)--> [ Este PC: backend + frontend ]
      | WiFi
   Los ~30 celulares  ->  abren  http://IP-DEL-PC:3000
```

Pasos:
1. Conecta el **PC al router por cable Ethernet** (más estable que WiFi).
2. En la config del router, reserva/fija la **IP del PC** (DHCP reservation) para
   que no cambie durante el evento. Anota esa IP (ej. `192.168.0.30`).
3. Los celulares se conectan **al WiFi del router** y abren `http://ESA-IP:3000`.

Con esto **un solo PC basta** para 30 dispositivos: la app manda datos diminutos.
No hace falta un segundo servidor. (Si quieres respaldo, ten un segundo portátil
apagado con esta misma copia y una copia de `backend/instance/` — pero solo uno
encendido a la vez).

---

## 2) Preparación (UNA vez, en casa CON internet)

1. **Abre el firewall** (para que los celulares puedan entrar):
   clic derecho en **`abrir-firewall.bat`** → **Ejecutar como administrador**.
2. **Instala todo:** doble clic en **`1-INSTALAR.bat`** (descarga dependencias y
   compila el frontend). Tarda unos minutos. *Esto ya se hizo en este PC.*

> Si Windows pregunta al arrancar por primera vez si permitir a Python/Node en la
> red, marca **Redes privadas** y **Permitir acceso**.

---

## 2.1) La víspera, CON internet: traer el campeonato

*(añadido el 9 de septiembre de 2026. **Este paso faltaba en el manual** y es
el que trae el evento: sin él, el PC arranca perfectamente y vacío.)*

El campeonato se inscribe en internet y **se corre aquí**. Entre las dos cosas
hay una bajada, y hay que hacerla **la víspera, con red**:

> **Antes, pon este PC al día** si hubo cambios desde el último evento: `git pull`
> en esta carpeta y otra vez **`1-INSTALAR.bat`**. Una versión vieja no avisa:
> ignora lo que no entiende del paquete, como las artes que acepta el campeonato.

1. En la instalación de **internet** (la VPS), entra como administrador y abre
   el campeonato → **Exportar paquete**. Se descarga un archivo `.json`.
2. Pásalo a este PC (USB, correo, lo que sea) y aquí, en **Admin →
   Campeonatos → Importar campeonato**, súbelo.
3. Sale una **vista previa** antes de escribir nada: dice cuántos usuarios,
   competidores e inscripciones va a traer. **Comprueba que esos números
   cuadran con los que enseña la VPS.** Si cuadran, confirma.
4. **Asigna contraseñas** a quien vaya a necesitarlas, en **Admin →
   Usuarios**. Las contraseñas **no viajan en el paquete** (a propósito), así
   que los usuarios importados llegan sin clave utilizable. Los jueces no
   necesitan ninguna: entran con el QR de su tatami (ver §3.1).

> **Se puede bajar tantas veces como haga falta.** El modo normal es
> *fusionar*: vuelve a traer lo nuevo y actualiza lo cambiado, **sin
> duplicar**. Si el jueves entran tres inscripciones más, se exporta otra vez
> el viernes, se importa otra vez, y aparecen.

> **Pero deja de poder hacerse en cuanto se compite.** Si aquí ya hay una
> llave activa o terminada, la importación se niega —podría pisar
> resultados—. **Así que la última bajada es la mañana del evento, si todavía
> hay red, y ANTES de activar la primera llave.**

> 🔒 **La última bajada, con «Para el evento» marcado** (en el panel de
> exportar, o `-ParaElEvento` en `scripts/paquete-campeonato.ps1`). Eso
> **cierra el campeonato en internet**: desde ese momento allí solo se puede
> mirar, y nadie toca inscripciones, llaves ni tatamis mientras corre aquí —
> si no, habría dos versiones del campeonato y no se notaría hasta subir. Las
> bajadas de prueba (el simulacro, la de dos días antes) van **sin** marcar.
> Al terminar, cuando los resultados hayan subido (§7.2), en internet:
> campeonato → **«Devolver a la nube»**.

> 📡 **Y esa bajada trae la llave para publicar en vivo.** Mientras el
> campeonato está cerrado en internet, el paquete lleva una llave que solo
> sirve para publicar los resultados de ESE campeonato. Al importarlo, este PC
> la guarda y, **cada vez que haya internet**, manda los resultados cada 3
> minutos: el público los ve en `campeonatos.dinamyt.org/resultados` con su
> hora («Resultados a las 11:42»). Sin red no pasa nada: el campeonato sigue
> igual y se manda cuando vuelva. Hace falta lo mismo que en §7.2:
> `CAMPEONATOS_ONLINE_URL=https://campeonatos.dinamyt.org` en `backend/.env`
> (si falta, la vista previa de la importación lo dice). En **Admin** se ve
> «Publicación en vivo: … último envío hace 2 min». La llave vale cuatro días
> y muere al «Devolver a la nube»; si crees que el paquete cayó en malas
> manos, en internet: campeonato → **«Retirar la llave»** (los resultados
> suben entonces al final, §7.2).

### Cómo saber de cuándo es la copia que tiene este PC

En **Admin → Campeonatos** hay una línea que lo dice:

> *Copia traída de la VPS · COPA NACIONAL · exportada el 7/10/2026, 18:42 ·
> hace 13 h · 12 usuarios · 148 competidores · 160 inscripciones*

Y **si la copia lleva más de un día** y todavía no se compite, la línea se
pone en dorado y lo avisa. Es la respuesta a la pregunta de las siete de la
mañana —*«¿esto trae las inscripciones del jueves?»*— sin tener que adivinar.

---

## 3) Encender el sistema el día del evento (sin internet)

*(reescrito el 10 de septiembre de 2026: antes decía «espera unos 15 segundos»,
que es adivinar. Ahora el propio arrancador espera y te dice cuándo.)*

1. Doble clic en **`INICIAR.bat`**. (`2-INICIAR.bat` sigue funcionando: llama
   a este.)
2. **Comprueba antes de arrancar** y, si algo falta, lo dice y **no arranca a
   medias**: si no está instalado, te manda a `1-INSTALAR.bat`; si un puerto
   está ocupado, te dice **qué programa** lo tiene.
3. Se abren **dos ventanas negras** (Backend y Frontend) y el arrancador
   **espera a que las dos contesten de verdad**. No hay que contar segundos:
   cuando dice **LISTO**, está listo.
4. Enseña **la dirección en grande y un código QR**. Los celulares apuntan la
   cámara al QR y entran: treinta personas no tienen que teclear una IP.

Para **apagar**: doble clic en **`APAGAR.bat`**.

> **¿Por qué no vale con cerrar las ventanas?** Casi siempre vale, pero no
> siempre: cerrar la ventana mata al `cmd` y **puede dejar al servidor vivo**
> escuchando en su puerto. El síntoma aparece después y disfrazado — al volver
> a encender, el puerto está ocupado «por nada», o peor, quedan dos backends
> escribiendo en la misma base. `APAGAR.bat` para lo que de verdad está
> escuchando en el 5000 y el 3000.

### Pruébalo la víspera, cuando todavía puedes arreglarlo

Doble clic en `INICIAR.bat` **no** es la única forma de saber si este PC está
listo. Desde una ventana de comandos, en la carpeta del proyecto:

```
INICIAR.bat --comprobar
```

Comprueba lo mismo que arriba y **no arranca nada**. Es la comprobación que
conviene hacer la noche antes, junto con la bajada del campeonato (§2.1).

### Si algo se tuerce, queda escrito

Cada arranque y cada apagado se anotan en **`local-<fecha>.log`**, en la misma
carpeta. Lleva lo que vio el arrancador: qué comprobó, cuánto tardó cada
servicio y qué falló. Lo que escriban el backend y el frontend se queda en SUS
ventanas — por eso siguen abiertas.

---

## 3.1) ⚠️ Aquí NO se entra con la cuenta de DINAMYT

*(añadido el 9 de septiembre de 2026)*

**Esto sorprende a todo el mundo la primera vez, y conviene decirlo la víspera y
no el sábado a las siete de la mañana.**

Desde agosto de 2026, en internet se entra a Campeonatos con la cuenta de DINAMYT
y sin segunda contraseña. **En el modo local eso no existe**: no hay internet, y
sin internet no hay ecosistema al que preguntar quién eres.

| En internet (`campeonatos.dinamyt.org`) | Aquí, en el PC del evento |
|---|---|
| Se entra con la cuenta de DINAMYT | Se entra con **el usuario y la contraseña de esta instalación** |
| Recuperar contraseña por correo | **No hay.** Sin correo que mandar |
| Cuentas nuevas desde el portal | **No hay.** Las crea el admin local |
| Invitaciones por WhatsApp | **No hay** |

**Las dos formas de entrar el día del evento, y no hay más:**

1. **El QR del tatami** — es la buena para los jueces. Admin → Campeonato →
   Tatami → **📱 QR** junto a cada juez. Lo escanea y entra directo a su rol, sin
   escribir nada. Dura 72 h, o sea todo el fin de semana.
2. **El usuario y la contraseña locales** — para el admin, y para quien necesite
   entrar sin QR.

> **Los usuarios que llegan en el paquete del campeonato vienen SIN contraseña.**
> Lo dice el propio informe al importar: *«5 usuario(s) se crearon SIN contraseña:
> los jueces entran con el QR de su tatami; si alguien necesita entrar con clave,
> asígnasela en Usuarios.»* Así que si alguien va a necesitar teclear su
> contraseña, **asígnasela la víspera**, con luz y sin prisa.

Sin internet no existe el ecosistema, y punto: la promesa de «una cuenta para
todo» se suspende esos días, y es a propósito.

---

## 4) Que los celulares NO se desconecten (red sin internet)

Como esta red **no tiene internet**, Android/iOS intentan "escapar" a datos
móviles o a otro WiFi. Configura cada celular así:

- **Apaga los datos móviles.**
- **"Olvida" otras redes WiFi** para que no salte a ellas.
- **Android:** en Ajustes de red, desactiva *"Cambiar a datos móviles"* /
  *"Conectividad adaptable"*.
- **iPhone:** desactiva *"Wi-Fi Assist"* y el *Auto-Join* de otras redes.
- **Recomendado:** en el navegador, *"Agregar a pantalla de inicio"* — la app se
  abre a pantalla completa y mantiene mejor la conexión.

Si un celular se desconecta un instante, **se reconecta solo** (el sistema
reintenta cada 2 segundos) y el juez no pierde lo que estaba registrando.

---

## 5) La letra se ve igual en todos (ya resuelto)

Las tipografías van **incrustadas en la app** (no se bajan de internet ni usan la
fuente del teléfono), y el tamaño está fijado para que ningún celular lo "infle".
Requisito: usar el sistema tal cual (`2-INICIAR.bat` sirve el build de producción,
que es donde las fuentes van optimizadas). No hay que hacer nada extra.

---

## 6) MUY IMPORTANTE: no toques las ventanas negras

En Windows, hacer **clic dentro de una ventana negra** (la del Backend o la del
Frontend) activa el modo *"Selección rápida"* y **CONGELA el programa completo**
hasta que se presione ESC o Enter. Se ve exactamente como la falla del evento:
todo aparece "sin conexión" aunque el servidor "esté encendido".

- No hagas clic ni selecciones texto dentro de esas ventanas. Minimízalas.
- Si alguien lo hizo (la barra de título dice "Seleccionar"), haz clic en la
  ventana y presiona **ESC**: todo revive al instante, sin reiniciar nada.
- Y **para apagar no se cierran: se usa `APAGAR.bat`** (ver §3). Cerrarlas
  puede dejar el servidor vivo por dentro.

---

## 7) Si la red falla en pleno combate (plan B)

- Cada juez, en su pantalla de puntuación, pasa solo a **registro local**: sus
  puntos se guardan en el teléfono aunque recargue. **Al volver la conexión se
  envían solos a la mesa**: al Juez Central le aparece "Registro local de
  jueces — por resolver" y con un toque los **aplica al marcador** (o los
  descarta); la libreta del juez se limpia sola.
- Además, existen paneles de contingencia que funcionan 100% en el
  dispositivo, sin servidor (ya no aparecen como botones en la pantalla de
  inicio; se abren escribiendo la dirección a mano):
  `http://IP-DEL-PC:3000/local?modo=combate` y
  `http://IP-DEL-PC:3000/local?modo=figuras`.
- Si un juez **recarga la página** o cambia de teléfono, entra de nuevo a su
  tatami sin problema: la conexión nueva reemplaza a la vieja automáticamente
  (a la sesión anterior le aparece "sesión abierta en otro dispositivo").

---

## 7.1) Novedades útiles para operar el evento

- **Respaldo automático de la BD**: cada 10 minutos se guarda una copia en
  `backend/instance/respaldos/` (se conservan las últimas 20). Si algo se
  daña, cierra todo y reemplaza `backend/instance/dinamyt.db` por el respaldo
  más reciente. (Se ajusta con `RESPALDO_MINUTOS` en `backend/.env`; 0 = off.)
- **Panel de conexiones**: el Juez Central ve arriba qué jueces están
  conectados en su tatami (verde = conectado). Si un juez aparece en rojo,
  no sigas puntuando hasta que reconecte.
- **QR de acceso por juez**: en Admin → Campeonato → Tatami → botón **📱 QR**
  junto a cada juez asignado. El juez lo escanea con la cámara (conectado al
  WiFi del evento) y entra directo a su rol, sin usuario ni contraseña.
- **PDF del sorteo**: en Admin → Llaves, cada llave tiene botón **📄 PDF** con
  el cuadro listo para imprimir y publicar en cartelera.
- **Número de combate del día** (Combate #N) visible en la pantalla pública y
  el panel del JC, y **"Próximos"** en la pantalla para que los siguientes
  competidores se preparen.
- **Anular un punto específico**: panel "Puntos del combate · anular" del JC —
  anula cualquier entrada (no solo la última) y queda constancia en el log.

---

## 7.2) Después del evento: los resultados suben solos (F8)

*(añadido el 24 de septiembre de 2026)*

> **Solo desde el propio PC del evento.** DINAMYT devuelve tu sesión a
> `http://localhost:3000` de ESTE ordenador, nunca a su IP de la red: desde un
> celular o desde otro portátil, el botón «Entrar con el portal DINAMYT» te
> dice que no se puede y por qué. Necesita el portal desplegado desde el 25
> de septiembre de 2026 o después.

Cuando el PC vuelve a tener internet, los resultados **suben solos** a la
instalación de internet — sin USB. Hace falta configurarlo **una vez**, en
`backend/.env` de este PC:

```
CAMPEONATOS_ONLINE_URL=https://campeonatos.dinamyt.org
ECOSYSTEM_JWKS_URL=https://id.dinamyt.org/auth/jwks
```

**Tiene que ser `https://`.** Lo primero que viaja es tu sesión de DINAMYT, y
en claro la leería cualquiera en la red del evento: con `http://` la subida
queda apagada y la ventana negra del backend lo dice al arrancar.

Con eso puesto, **durante el evento no cambia nada**: sin internet, los jueces
siguen entrando por QR (ya no se espera al ecosistema) y el admin con la
contraseña local.

**El lunes, con red:**

1. Abre Campeonatos **en este mismo PC** (`http://localhost:3000`) y **entra
   con tu cuenta de DINAMYT** (no con la contraseña local). Es tu sesión la
   que sube: aquí no se guarda ninguna llave. Dura media hora; si no terminó,
   vuelve a entrar. Solo suben los campeonatos que organizas tú.
2. En `/admin` aparece «N campeonato(s) con resultados pendientes de subir».
   Se van solos en uno o dos minutos; o pulsa **Subir ahora**.
3. Si algo falla, la línea dice por qué (sin destino, sin sesión, un combate
   en marcha, el último error) y **el USB de siempre sigue funcionando**:
   Reportes → Exportar resultados → en internet, Importar resultados.

No sube nada mientras haya una llave activa. Y lo que ya subió no se vuelve a
subir; si corriges un podio, sube la corrección.

---

## 8) Si algo falla

- **Los celulares no cargan la página:** ¿corriste `abrir-firewall.bat` como
  administrador? ¿El celular está en el WiFi del router y usas la IP correcta?
  El firewall debe permitir **los puertos 3000 y 5000** (el marcador en vivo y
  la API hablan directo con el 5000).
- **Carga el frontend pero no guarda / no marca en vivo:** revisa que la ventana
  del **Backend** esté abierta, sin errores y **sin modo Selección** (ver
  sección 6). Presiona ESC en esa ventana por si acaso.
- **Cambió la IP del PC:** no hay que recompilar; solo abre la nueva
  `http://NUEVA-IP:3000` en los celulares. (Por eso conviene reservar la IP.)
- **Reiniciar desde cero la base de datos:** cierra todo y borra la carpeta
  `backend/instance/`; al volver a iniciar se recrea con el admin y las categorías.
- **Un juez no puede entrar a puntuar** («No estás asignado a este tatami con
  ese papel», o «Para puntuar hay que entrar con tu usuario o con el QR»).
  Desde el 25 de septiembre de 2026 solo puntúa quien tiene permiso: el admin
  dueño del campeonato, o el juez **asignado a ese tatami con ese papel**. Lo
  normal es que falte la asignación: asígnalo en el tatami y dale su QR otra
  vez. **Si con gente delante no hay forma**, la salida de emergencia es
  `TATAMI_SIN_IDENTIDAD=1` en `backend/.env` y reiniciar el backend (APAGAR.bat
  e INICIAR.bat): vuelve a dejar puntuar sin identidad, como antes. **Quítalo al
  terminar** — con eso puesto, cualquiera en el WiFi puede puntuar.
- **Los QR de los jueces dejaron de valer tras actualizar:** la primera vez,
  INICIAR.bat genera un secreto de sesiones propio para este PC (el de ejemplo
  está en el repositorio y con él cualquiera fabricaba una sesión de
  administrador). Los QR anteriores se firmaron con el viejo: genéralos otra
  vez. Pasa una sola vez; por eso conviene correr `INICIAR.bat --comprobar`
  **la víspera**.
