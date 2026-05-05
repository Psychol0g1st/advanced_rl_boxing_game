Örömmel elkészítem! Egy monorepo (egy közös kódtár) felépítése tökéletes választás ehhez a projekthez, mivel így a szimulátor (TypeScript) és az ágens (Python) könnyedén osztozhat a közös adatvezérelt rétegen (a JSON katalóguson és a modelleken).

Íme a monorepo könyvtárszerkezetét és a modulok felelősségét bemutató Markdown dokumentáció. Ezt elmentheted például `MONOREPO_STRUCTURE.md` néven.

```markdown
# RL Bútor Konfigurátor PoC – Monorepo Architektúra

Ez a dokumentum a projekt könyvtárszerkezetét és a modulok felelősségét definiálja. A rendszer egyetlen monorepóban kap helyet, amely szigorúan szétválasztja az adatokat, a 3D szimulációt és a mesterséges intelligenciát, de biztosítja a gyors iterációt és a közös fejlesztési környezetet.

## 📁 A Gyökérkönyvtár (Root) Felépítése

```text
rl-furniture-poc/
├── data/                       # Közös adatvezérelt réteg (Metaadatok és .glb modellek)
├── simulation/                 # SvelteKit + TypeScript / Babylon.js Szimulációs Környezet
├── ai_agent/                   # Python / Ray RLlib Tanítási Szerver
├── docs/                       # Minden specifikáció és dokumentáció
│   ├── ARCHITECTURE.md         # A PoC céljai, szabályai és működési elve
│   └── MONOREPO_STRUCTURE.md   # A mappaszerkezet és modulok felelősségének leírása
├── .gitignore
└── README.md                   # Projekt belépési pont és rövid összefoglaló
```

---

## 📂 1. `data/` – A Közös Adatvezérelt Réteg

Ez a könyvtár helyettesíti a jövőbeli adminisztrációs adatbázist. Mind a szimulátor, mind a Python szerver innen olvassa ki a szabályokat.

```text
data/
├── parts_catalog.json      # Az alkatrészek (asztallap, láb) definíciói, tömege, és a socketek koordinátái
├── rules.json              # A kompatibilis csatlakozási pontok (socket) szabályrendszere
└── models/                 # A 3D vizuális erőforrások
    ├── table_top.glb       # Asztallap 3D modell (csak mesh és bounding box)
    └── leg.glb             # Láb 3D modell
```

---

## 📂 2. `simulation/` – A 3D Szimulátor (Kliens)

A TypeScript alapú környezet, amely vizualizálja a teret, futtatja a Havok fizikai motort, és meghatározza az állapotokat[cite: 1]. 

```text
simulation/
├── package.json            # Node.js csomagok (Vite, Babylon.js, ws)
├── tsconfig.json
├── vite.config.ts          # Vite build konfiguráció a böngészős futtatáshoz
└── src/
    ├── browser.ts          # Belépési pont a böngészős, vizuális bemutató módhoz
    ├── headless.ts         # Belépési pont a Node.js NullEngine módhoz (RL tanításhoz)[cite: 1]
    ├── core/
    │   ├── EngineSetup.ts  # Babylon.js motor és Havok fizika inicializálása[cite: 1]
    │   └── SceneManager.ts # A 3D jelenet (fények, kamerák, környezet) kezelése
    ├── entities/
    │   ├── CatalogLoader.ts# A `data/parts_catalog.json` aszinkron beolvasása
    │   └── PartBuilder.ts  # A .glb modellek betöltése és a socketek ráillesztése
    └── bridge/
        ├── WsClient.ts     # WebSocket kliens, ami kapcsolódik a Python szerverhez[cite: 1]
        └── StateMapper.ts  # A Babylon.js 3D tér konvertálása Gymnasium által értelmezhető JSON formátummá
```
* **Kritikus funkció:** Ez a modul kétféleképpen futtatható. Fejlesztéskor a `browser.ts` indul el (hogy lássuk a 3D-t), míg tanításkor a `headless.ts` indul el szerveroldalon, grafika nélkül, a maximális sebességért[cite: 1].

---

## 📂 3. `ai_agent/` – A Mesterséges Intelligencia (Szerver)

A Python alapú AI mag, amely az elosztott tanításért, az akciómaszkolásért és a neurális hálózatokért felel. Kifejezetten Apple M1 Max (MPS) architektúrára optimalizálva.

```text
ai_agent/
├── requirements.txt        # Python csomagok (ray[rllib], torch, gymnasium, websockets)
├── train.py                # A fő script, amely elindítja a Ray klasztert és a PPO tanítást[cite: 1]
├── server/
│   └── ws_server.py        # Aszinkron WebSocket szerver az állapotok és akciók adásvételéhez[cite: 1]
├── env/
│   ├── furniture_env.py    # A Gymnasium egyedi környezet (CustomEnv) implementációja[cite: 1]
│   └── space_config.py     # A Dict, Box, és Discrete terek (Observation & Action Space) definíciói[cite: 1]
├── network/
│   ├── gnn_model.py        # A Gráf Neurális Hálózat (GNN) PyTorch modulja[cite: 1]
│   └── action_masking.py   # A TorchRLModule kiterjesztése az érvénytelen lépések (-\\infty logit) kizárására[cite: 1]
└── config/
    └── curriculum.yaml     # A Curriculum Learning fázisainak beállításai (pl. mikor lépjünk a 2. fázisba)[cite: 1]
```
* **Kritikus funkció:** Az `env/furniture_env.py` nem egy önmagában futó fizikai szimuláció, hanem egy "Wrapper" (burkoló osztály), amely fogadja a TypeScript-től a WebSocketen beérkező JSON adatokat, és továbbítja azokat a Ray RLlib algoritmusának[cite: 1].
```

Ezzel a struktúrával a projekt gyönyörűen átlátható marad. Ha megvagyunk a dokumentációval, akkor technikailag a nulladik kódolási lépés a `data/parts_catalog.json` pontos felépítése és a TypeScript-oldali betöltésének (`CatalogLoader.ts`) megírása lenne, mivel erre épül a teljes 3D tér és az RL környezet is. 

Szeretnéd, hogy ezzel folytassuk?
