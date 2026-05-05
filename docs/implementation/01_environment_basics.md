# Fejlesztési Feladat: RL Konfigurátor Szimulációs Környezet és Frontend (PoC)

## 1. A Feladat Kontextusa és Célja
A cél egy moduláris bútor-konfigurátor 3D-s szimulációs környezetének lefejlesztése, amely kiszolgálja mind az emberi felhasználókat (manuális, vizuális mód), mind egy Mesterséges Intelligencia ágenst (Headless mód, WebSocket API-n keresztül)[cite: 2]. A geometria és a csatlakozási pontok (sockets) a `.glb` fájlokba ágyazott `Empty` (TransformNode) objektumokból kerülnek kiolvasásra.

## 2. Technológiai Stack
* **Futtatókörnyezet:** Node.js v24 (LTS).
* **Keretrendszer:** SvelteKit (Svelte 5 preferált). Cél: `@sveltejs/adapter-node` használata a dedikált szerveroldalhoz.
* **UI Komponenskönyvtár:** Tailwind CSS alapú Svelte UI package használata kötelező (pl. **shadcn-svelte**, **Skeleton**, vagy **daisyUI**). Cél: gyors, reszponzív és egységes adminisztrációs felület kialakítása.
* **Adatbázis:** SQLite (pl. `better-sqlite3` + opcionálisan Drizzle ORM). Cél: Egyszerű, gyors, fájl-alapú relációs adatbázis az admin felület és a katalógus kiszolgálására.
* **3D & Fizika:** Babylon.js (v6+) + Havok Physics.

## 3. Architektúra és Felelősségek

A rendszernek három fő pillért kell kiszolgálnia egyetlen kódbázison (monorepo / SvelteKit projekten) belül:

### 3.1. Adatbázis és Szerver API (SvelteKit Backend)
* Hozd létre az adatbázis sémát a katalógus számára (Alkatrész azonosító, név, `.glb` útvonal, tömeg, metaadatok).
* Készíts API végpontokat (REST vagy tRPC), amelyeket a kliens és a headless szimulátor hívhat a katalógus adatok lekéréséhez.

### 3.2. Headed Mód (Manuális UI - SvelteKit Frontend)
* Fejlessz egy vizuális Svelte komponenst (Canvas), amely inicializálja a Babylon.js motorját és a Havok fizikát a böngészőben.
* **UI Integráció:** Építs egy letisztult elrendezést a kiválasztott UI package elemeivel (pl. oldalsáv a katalógusnak Kártyákkal/Listákkal, fő terület a 3D Canvasnek).
* **Képesség:** A felhasználó a UI-ról (katalógus lista) behúzhat (vagy gombnyomással betehet) alkatrészeket a 3D térbe.
* **Socket Parsing:** A betöltött `.glb` fájlokból automatikusan olvassa ki a `SOCKET_MALE_...` és `SOCKET_FEMALE_...` nevű `TransformNode`-okat.
* Mutasson vizuális visszajelzést (pl. kis gömböket) a socketek helyén hibakeresés céljából.

### 3.3. Headless Mód (RL API - Node.js szerveroldal)
* Mivel a SvelteKit API végpontjai kérés-válasz alapúak, a folyamatos RL szimulációhoz egy dedikált aszinkron futtató környezet kell. 
* Írj egy dedikált TypeScript szkriptet (pl. `src/lib/server/rl_simulator.ts`), amely a SvelteKit szerver indulásakor, vagy önálló Node.js folyamatként elindul.
* Ez a szkript a Babylon.js `NullEngine`-jét használja (nincs grafikus renderelés, csak memória és fizika)[cite: 2].
* Indítson egy **WebSocket (ws)** szervert a definiált porton, amelyen az RL ágens utasításokat küldhet (pl. "Tedd be ezt az alkatrészt ehhez a sockethez"), és visszaküldi az új fizikai állapotot és a szabad socketeket.

---

## 4. Elfogadási Kritériumok (Definition of Done)

Egyértelmű ellenőrzési célok, amelyek teljesülése esetén a feladat késznek nyilvánítható:

### Adatbázis és Katalógus teszt
- [ ] Az adatbázis tartalmaz legalább 2 teszt alkatrészt ("Lap" és "Pillér") a megfelelő `.glb` útvonalakkal.
- [ ] A `GET /api/catalog` végpont helyesen, JSON formátumban visszaadja az alkatrészek listáját.

### Headed Mód (Böngészős) Teszt
- [ ] Az alkalmazás megnyitásakor a felület a kiválasztott UI package komponenseiből (gombok, kártyák, layout) épül fel, és a 3D Canvas hiba nélkül betöltődik.
- [ ] Gombnyomásra egy `.glb` modell betöltődik a térbe, és a gravitáció hatására leesik (a Havok fizika működik).
- [ ] A konzolon (vagy a UI-on) megjelenik a betöltött modellből automatikusan kiolvasott összes socket (Név, Típus [Male/Female], és 3D koordináta).

### Headless Mód (RL API) Teszt
- [ ] A `NullEngine`-t és WebSocket szervert futtató szkript hiba nélkül elindul terminálból.
- [ ] Egy külső teszt kliens (pl. Postman vagy egy egyszerű node ws kliens) sikeresen felcsatlakozik a WebSocketre.
- [ ] A kliens küld egy `{ action: "spawn", partId: "piller_01" }` üzenetet, mire a szerver válaszol az új állapot JSON objektumával, megerősítve, hogy a szimulált 3D térben létrejött az elem, és listázza annak szabad csatlakozási pontjait.
