# RAAD 2027 — plan rada (verzija 2, prioritizovana)

**Rok za prijavu: 18. januar 2027.** Danas je 25. decembar 2026 → ~3,5 nedelje, uporedo sa finalnim projektom iz computer visiona.
Zato je plan podeljen na **MORA** (minimalni put do prihvatljivog rada) i **AKO OSTANE VREMENA**. Sve što nije u MORA slobodno preskoči.

Polazište: tvoj plan `RAAD_2027_submission_plan.md` (audit, statistika, poštenje tvrdnji) — sve to ostaje. Ovaj dokument dodaje ono što sam našao u kodu projekta [etf_robotics_aic](https://github.com/etf-robotics/etf_robotics_aic) i u tezi, i preslaže prioritete.

---

## 0. Pravila konferencije (proveriti CFP PDF još jednom)

| Stavka | Vrednost |
|---|---|
| Puni rad | **18. 1. 2027.** |
| Odgovor | 22. 2. 2027. |
| Finalna verzija | 8. 3. 2027. |
| Konferencija | 2–4. 6. 2027, Dubrovnik (bar jedan autor uživo) |
| Obim | **max 8 strana**, Springer Proceedings šablon (serija *Mechanisms and Machine Science*) |
| Prijava | CMT, **Main Track** — https://cmt3.research.microsoft.com/RAAD2027/ |
| Tema | "AI in robotic technology" / "Grasping, handling, and intelligent manipulation" |
| Nepoznato | da li je recenzija anonimna → pogledati CFP PDF pre unosa imena u rad |
| Bonus | IFToMM Young Delegates: 2 × 500 USD putne stipendije za studente (rok 3 nedelje posle prihvatanja) |

---

## 1. Glavna poruka rada (izmenjena)

Tvoja formulacija ("više podataka popravlja poravnanje, ali ne i umetanje") je tačna, ali podaci i kod pokazuju nešto **konkretnije i jače**:

> Sve politike (ACT i DP, 1k / 10k / 30k demonstracija) zaustavljaju se na skoro istom mestu — medijana d_min ≈ 47 mm — i tamo stoje dok ih evaluacija ne prekine (`failed_stationary`, 80–100 % epizoda). To mesto se poklapa sa **tačkom prelaza faza u oracle state-machine-u**, gde oracle po dizajnu usporava do nule. Politike nauče *gde* da stanu, ali ne nauče *kada i kako* da pređu u fazu umetanja.

Ovo je doprinos koji recenzent može da proveri, i koji je relevantan šire: svako ko pravi demonstracije skriptovanim state-machine planerom (vrlo čest slučaj) može da upadne u isti problem.

**Predlog naslova** (konačan tek kad se hipoteza proveri, korak M2):
- *Stalling at the Waypoint: Phase-Transition Failures of Imitation-Learned Policies in Precision Cable Insertion*
- rezerva ako se hipoteza ne potvrdi: *On the Data Scaling and Execution Limits of Imitation Learning Policies for Precision Cable Insertion* (tvoj naslov)

**Šta NE tvrditi:** da je DiffIK / odsustvo sile dokazani uzrok (teza i `docs/05` to tvrde — ublažiti), da je DP bolji od ACT-a, da rezultati važe na realnom robotu.

---

## 2. Šta sam našao u kodu i dokumentaciji

### 2.1. Oracle i plato od ~47 mm  — **najvažnije**
Iz [`scripts/il/path_planners/port_insertion.py`](https://github.com/etf-robotics/etf_robotics_aic/blob/main/scripts/il/path_planners/port_insertion.py) i `scripts/il/config/oracle.yaml`:

| Faza | Od → do | Brzina |
|---|---|---|
| APPROACH | start → *approach point* = 50 mm iznad ulaza + bočni jitter (uniformno u disku, R = 20 mm) | scale 0.6, **`end_speed: 0.0`** |
| ALIGN | approach point → 50 mm iznad ulaza, na osi | scale 0.8 |
| INSERT | 50 mm iznad ulaza → sedište | **scale 0.1** (vrlo sporo) |

(`standoff_m = 0.05`, `approach_jitter_m = 0.02`, isti default u `collect_demos.py`.)

Poklapanja sa rezultatima:
- **d_min plato ≈ 47 mm** ↔ standoff 50 mm. Razliku od nekoliko mm treba objasniti: d_min je vrh konektora → sedište, a planer cilja EEF/TCP okvir (offset `tcp_in_eef`), plus dubina ulaz→sedište.
- **Off-axis medijana DP 30k ≈ 11,8 mm** ↔ medijana radijusa uniformnog diska R = 20 mm je **14,1 mm**. To sugeriše da politike staju oko *approach point-a*, tj. **pre ili tokom ALIGN-a**, a ne na samom ulazu.
- **`failed_stationary`** = vrh se pomerio < 1 mm tokom 3 s van cilja (`specs.py`: `stationary_movement_threshold=0.001`, `stationary_required_seconds=3.0`). INSERT u demonstracijama je spor (scale 0.1), pa male akcije politike lako padnu ispod tog praga.

→ Ovo je **hipoteza**, proverava se jeftino (M2, M3) bez novih treninga.

### 2.2. Budžeti treninga — usklađeni po veličini dataset-a, ne između arhitektura
Iz tabele `tab:compute` u tezi (generisana iz wandb-a, `teza_compute.py`), `docs/04` i `docs/06`:

| Run | Koraci | Batch | Epohe |
|---|---:|---:|---:|
| ACT 1k / 10k / 30k | 17k / 169k / 512k | 64 | **≈4 / ≈4 / ≈4** |
| DP 1k / 10k / 30k | 5k / 66k / 200k | 32 / 64 / 64 | **≈0,6 / ≈1,6 / ≈1,6** |

- **Unutar arhitekture** budžet je usklađen po epohama za 10k i 30k (to je ono što si radio, i to je ispravno za data-scaling). Izuzetak je DP 1k (≈0,6 epoha, batch 32, `dp_phase_smoke1k`) — navesti.
- **Između arhitektura nije** — DP ima ~2,5× manje epoha od ACT-a. Metodologija teze (red ~796) to tačno kaže; samo je rečenica u zaključku ("with a matched training budget (by number of epochs)", red ~1090) dvosmislena. U radu pisati: *"matched across dataset sizes within each architecture (≈4 epochs ACT, ≈1.6 epochs DP)"*.
- DP sa ~1,6 epoha je verovatno nedotreniran u odnosu na uobičajenu praksu → navesti kao ograničenje.

### 2.3. Ostali confound-i koje recenzent može da nađe
1. **DP 10k bez random crop-a** (`crop_shape=None`), a jedini uspeh na 10k (1/50) je baš tu. Navesti u tabeli konfiguracija.
2. **Konektor u evaluaciji:** dataset je snimljen **bez vidljivog konektora** (bare tip, `docs/07`), a `eval_demos.py` po defaultu **renderuje konektor** (retarget .glb→.usd) osim ako se ne da `--no_connector_retarget`. U `aux_eksperimenti/` postoji kontrola "ACT-full with a bare tip". **Proveriti kojim flagom su rađene kanonske evaluacije.** Ako je konektor bio vidljiv → vizuelni distribution shift između treninga i evaluacije; tada rezultat kontrole sa bare tip-om mora u rad.
3. **Dome light randomizacija** (`docs/07`) daje neke tamne epizode — pomenuti kao izvor šuma ili proveriti u videima.
4. **Pomoćna glava za fazu** (aux phase head, 3 klase) postoji u oba modela tokom treninga — mora da se opiše u metodologiji (nije "vanilla" ACT/DP u treningu, iako je inferencija identična).
5. **ACT ima 0 uspeha i na checkpoint-u 420k** (najmanji L1) → dobar argument da problem nije izbor checkpoint-a.

### 2.4. Statistika (izračunato)
| Model | Uspeh | Wilson 95 % CI |
|---|---:|---:|
| ACT 30k (3 eval seed-a) | 1/150 | 0,12–3,68 % |
| DP 30k (3 eval seed-a) | 2/150 | 0,37–4,73 % |
| 1k i 10k (1 seed) | 0/50 | 0–7,13 % |
| DP 10k | 1/50 | 0,35–10,50 % |

Intervali se potpuno preklapaju → **nema razlike između arhitektura**. Seed-ovi su evaluacioni, trening je po jedan po konfiguraciji.

### 2.5. Artefakti (sve postoji, ništa ne treba ponovo trenirati)
- Checkpoint-i svih 6 runova: HF `Mihajlo04/aic-port-insertion-policies` (privatno).
- Svi `metrics.csv` + videi: HF dataset `Mihajlo04/aic-port-insertion-eval` (privatno, ~600 MB).
- Dataset 30 290 epizoda (47 GB) **samo lokalno** na mašini gde je snimljen → za M2 treba pristup toj mašini (ili lab PC preko Tailscale-a).

---

## 3. MORA — minimalni put (≈ 25–30 h tvog vremena)

| # | Zadatak | Gde | Procena | Šta Claude može da preuzme |
|---|---|---|---:|---|
| M1 | Skinuti `aic-port-insertion-eval` sa HF lokalno i napraviti centralnu tabelu iz `metrics.csv` (SR, Wilson, medijane d_min / off-axis, po seed-u i ukupno) | lokalno | 2 h | skripta + tabela, ti samo pokreneš download |
| M2 | **Provera hipoteze iz demonstracija:** za ~200 epizoda iz dataset-a nacrtati normu akcije i fazu (`annotation.phase`) u funkciji rastojanja vrh→sedište. Očekivanje: pad akcije na ~0 i promena faze oko 47–50 mm | mašina sa dataset-om | 3 h | skripta |
| M3 | **Geometrija:** izračunati d_min i off-axis *oracle* waypoint-a (approach point, above-entrance) za iste scene i uporediti sa distribucijom gde politike staju (ECDF preklop) | isto | 2 h | skripta |
| M4 | Proveriti flag konektora u kanonskim evaluacijama (`--no_connector_retarget` ili ne) i rezultat `aux_eksperimenti/` | `summary.txt` / log u HF eval repo | 0,5 h | pročitam ako skineš |
| M5 | Tabela konfiguracija svih 6 runova (koraci, epohe, batch, LR, crop, augmentacije, aux head) iz `config.json` checkpoint-a | HF checkpoint-i (samo `config.json`, ne težine) | 1 h | parsiranje i tabela |
| M6 | Springer šablon + kostur rada (8 str.) | lokalno | 1 h | **ceo kostur** |
| M7 | Pisanje: Intro, Related Work, Method, Setup, Results, Discussion | lokalno | 10–12 h | **prvi nacrt svake sekcije** iz teze + rezultata M1–M5; ti ispravljaš |
| M8 | 4 figure (setup, data scaling, ECDF + oracle waypoint, primer neuspeha) | lokalno | 3 h | skripte za 2–4; figura 1 iz teze |
| M9 | Mentor: autorstvo (Dobrica za oracle/dataset), redosled, afilijacije, interna recenzija | — | 1 h + čekanje | mejl nacrt |
| M10 | CMT prijava, potvrda | — | 1 h | checklista |

### Status (25. 12. 2026)
- **M1 ✅** `raad2027-paper/scripts/make_tables.py` → `tables/results.tex`. Brojevi se slažu sa tezom (ACT 1/150, DP 2/150; DP 30k d_min IQR 46,3–47,5 mm; off-axis DP 30k 9,1 mm pooled).
- **M5 ✅** iz `train_config.json`: svi runovi trening seed 1000; ACT ima photometric+affine augmentacije, DP nema (samo random crop, a DP 10k ni to). Tabela je u `sections/04_setup.tex`.
- **M4 ⚠️ delimično:** kontrola `act_full_bare_tip` ima samo 5 epizoda (0 uspeha, isti plato ~47 mm). Koji flag je korišćen u kanonskim eval-ima i dalje nije zapisano — proveriti komandu/log na mašini gde su rađeni.
- **M6 ✅** kostur u `raad2027-paper/` (llncs), kompajlira se na 8 strana.
- **M7 🟡** rad prepisan oko nalaza "port entrance" (27. 12.): novi naslov *Stuck at the Port Entrance: Contact-Transition Failures of Imitation-Learned Policies in Precision Cable Insertion*, nove sekcije 3.4 (lokalizacija), 5.2–5.3, diskusija i zaključak; slike `m2_demo_profile.pdf` i `m3_stops_vs_waypoints.pdf` u radu; 8 strana, bez overfull box-ova, ~pola strane rezerve za Sliku 1. Ostali TODO-ovi: Slika 1, e-mail, zahvalnica, M4 (connector render), reference za implicit BC/BeT i IndustReal/Factory.
- Napomena: observacija **sadrži** wrist force/torque (56-D stanje), pa u radu ne pisati "bez senzora sile", nego "akcioni prostor bez sile/compliance-a".
- **M2 ✅ / M3 ✅ (27. 12. 2026, svih 30 234 epizoda, parquet kopiran sa dunava uz Filipovo odobrenje):**
  - Geometrija iz demonstracija: above-entrance waypoint je **94,9 mm** od sedišta, a **ulaz u port 44,9 mm** (dubina SFP kaveza ≈ 45 mm). Plato politika (~47 mm) je dakle **ulaz u port, a ne waypoint** → hipoteza "staje na waypoint-u" je **odbačena**.
  - Demonstracije na ulazu (bin 44–46 mm): brzina vrha pada sa ~63 na **5,3 mm/s**, tu provode **7× više vremena** nego u susednim binovima, a komandovani korak skače na **9,5 mm** (najveći u INSERT fazi). Oracle je open-loop: cilj odmiče dok je vrh zaustavljen kontaktom, pa greška praćenja raste i "progura" konektor. Taj guranje nije funkcija vidljivog stanja (zavisi od skrivenog vremena plana).
  - Demonstracije **nigde ne staju** (0 % frejmova zadovoljava test od 1 mm / 3 s).
  - Politike: **DP 30k** staje na ulazu u 77 % neuspeha (aksijalno 46,6 mm, bočno 9,5 mm → leži na ivici otvora). **ACT** u 65–78 % ode aksijalno ispod ulaza, ali 22–33 mm bočno → promaši port i spusti se pored njega. Dva različita tipa greške.
  - Predlog naslova: *"Stuck at the Port Entrance: How Imitation-Learned Policies Fail at the Contact Transition in Precision Cable Insertion"* (ili zadržati rezervni). Sekcije 1, 5, 6 prepraviti sa "waypoint" na "port entrance / contact".
  - Vrh = `eef_pos_b` (`sfp_tip_link`), ne `tcp_pos_b` (`gripper_tcp`). Stanje nema pozu porta → sedište = srednja vrednost poslednjih 5 frejmova uspešne epizode (±3 mm).

**M2 + M3 su ključ celog rada.** Ako hipoteza prođe → nov naslov i jaka priča. Ako ne prođe → ostaje tvoj naslov i priča "alignment ≠ insertion", i rad je i dalje podnošljiv; tada samo ublažiti sekciju 2.1.

---

## 4. AKO OSTANE VREMENA (redom po vrednosti)

| # | Zadatak | Zašto | Cena |
|---|---|---|---|
| A1 | **Eval ablacija bez novog treninga:** DP 30k i ACT 30k, 50 epizoda, sa `stationary_required_seconds` 3 s → 15 s (ili isključeno) | Razdvaja "politika sporo kreće INSERT" od "politika ne zna dalje". Direktno testira hipotezu. | ~2 h GPU + 1 h tvog vremena (lab PC preko Tailscale) |
| A2 | Ista ablacija sa `--no_connector_retarget` ako M4 pokaže da je konektor bio vidljiv | Uklanja vizuelni confound | ~2 h GPU |
| A3 | Za ACT: predikcija aux phase head-a na platou (iz rollout-a) | Ako predviđa INSERT a stoji → jak dokaz | 3–4 h, traži izmenu eval skripte |
| A4 | Montaža frejmova jedne epizode na platou (`teza_montaza_en.py`) | Figura 4 | 1 h |

---

## 5. NE raditi do 18. januara
- Nove treninge (više seed-ova, izjednačavanje epoha, novi crop).
- Novi dataset (npr. drugačiji `standoff_m` / `end_speed`) — **to je odličan future work**, napisati ga u Discussion kao direktan test.
- Force controller, DAgger, RL, nove arhitekture, realni robot.

---

## 6. Struktura rada (8 strana)

| Sekcija | Strane | Sadržaj |
|---|---:|---|
| Abstract | 0,25 | problem → setup → plato → mehanizam → implikacija |
| 1. Introduction | 1 | precizno umetanje; IL iz skriptovanih demonstracija; pitanje: *gde i zašto politike otkazuju*; 3 doprinosa |
| 2. Related Work | 0,75 | ACT, DP, LeRobot; insertion/contact-rich; compounding error / DAgger; multimodalnost i fazni prelazi u BC |
| 3. Task & Method | 1,5 | UR5e + SFP u Isaac Lab; oracle state machine (tabela faza iz 2.1); informaciona asimetrija; DiffIK; ACT/DP + aux phase head |
| 4. Experimental Setup | 0,75 | tabela konfiguracija (M5) sa **stvarnim** epohama i crop razlikom; protokol, terminacije (3 mm/4°/0,5 s; 1 mm/3 s) |
| 5. Results | 1,75 | SR + Wilson; data scaling (d_min, off-axis); **plato vs. oracle waypoint (M2/M3)**; tipovi neuspeha |
| 6. Discussion | 1 | mehanizam; šta ne znamo (percepcija vs. politika vs. kontroler); ograničenja (1 trening seed, DP epohe, sim-only, konektor); future work (`standoff`/`end_speed` ablacija, sila) |
| 7. Conclusion | 0,25 | |
| References | ostatak | ~20–25 referenci |

### Doprinosi (predlog)
1. Kontrolisana evaluacija ACT i DP na milimetarskom umetanju SFP kabla na tri veličine dataset-a (1k–30k demonstracija), sa iskrenom statistikom.
2. Identifikacija arhitekturno- i podatkovno-nezavisnog platoa zaustavljanja, i njegovo povezivanje sa tačkom prelaza faza u oracle demonstracijama.
3. Praktične preporuke za generisanje demonstracija skriptovanim planerima (izbegavati nultu brzinu na prelazima faza, eksplicitna faza kao ulaz/izlaz, itd.) — formulisati kao preporuke, ne kao dokazane.

---

## 7. Figure (max 4)
1. **Setup** — postojeća slika iz teze + šema faza (APPROACH → ALIGN → INSERT sa 50 mm standoff-om).
2. **Data scaling** — medijana d_min i off-axis za 1k/10k/30k, obe arhitekture (iz M1).
3. **Plato vs. oracle** — ECDF d_min politika + vertikalna linija/raspodela oracle waypoint-a (M3); opciono norma akcije demonstracija vs. rastojanje (M2) kao drugi panel.
4. **Primer neuspeha** — 4–5 frejmova jedne epizode koja stoji na platou.

---

## 8. Pitanja recenzenata i odgovori

| Pitanje | Odgovor u radu |
|---|---|
| Zašto je SR ~1 % uopšte rezultat? | Rad nije o SR nego o *lokalizaciji i mehanizmu* neuspeha; plato je robustan na arhitekturu i 30× više podataka. |
| Da li je poređenje ACT/DP fer? | Ne tvrdimo superiornost; budžeti su navedeni (4 vs. 1,6 epohe); plato je zajednički uprkos razlici. |
| Je li veličina dataset-a jedina promenljiva? | Ne za DP 10k (crop) — navedeno u tabeli. |
| Varijansa? | 3 eval seed-a za pune modele; 1 trening seed — navedeno kao ograničenje. |
| Da li je problem u kontroleru? | Ne možemo da izolujemo; mehanizam iz demonstracija je konzistentniji sa podacima; kontroler ostaje mogućnost. |
| Šta je tvoj doprinos u odnosu na oracle? | Oracle i dataset: Dobrica Janković (autor ili zahvalnica — dogovor sa mentorom); trening, evaluacija i analiza: ti. |
| Reproduktivnost? | Kod javan (GitHub), checkpoint-i i eval artefakti na HF → **pre prijave razmisliti da se HF repoi učine javnim** (ili navesti "available on request"). |

---

## 9. Kalendar (uz CV projekat)

| Period | MORA | Sati |
|---|---|---:|
| 26–29. 12. | Tailscale pristup; M1, M4, M5 (lokalno, iz HF) | 4 |
| 30. 12. – 3. 1. | M2, M3 na mašini sa dataset-om; odluka o naslovu | 5 |
| 4–6. 1. | M6 + nacrti sekcija (Claude) → ti čitaš i ispravljaš Method/Setup | 4 |
| 7–11. 1. | Results + Discussion, figure (M8); A1 ako ima GPU | 7 |
| 12–13. 1. | Šalješ mentoru (M9) | 1 |
| 14–16. 1. | Ispravke po mentoru, 8 strana, reference | 4 |
| **17. 1.** | **Prijava u CMT (dan rezerve pre roka)** | 1 |

Ako se CV projekat zaoštri: prvo otpada sve iz sekcije 4, zatim M3 (ostaje samo M2), i rad se piše sa rezervnim naslovom.

---

## 10. Kontrolna lista

**Podaci i provere**
- [ ] M1 centralna tabela iz `metrics.csv` (po seed-u + ukupno), Wilson
- [ ] M2 akcija/faza vs. rastojanje u demonstracijama
- [ ] M3 oracle waypoint vs. plato; objašnjena razlika 47 vs. 50 mm
- [ ] M4 flag konektora u kanonskim eval-ima
- [ ] M5 tabela konfiguracija iz `config.json`

**Ispravke tvrdnji iz teze**
- [ ] Izbaciti "matched training budget (by epochs)"
- [ ] Ublažiti "dominantno ograničenje je DiffIK bez sile"
- [ ] Eval seed ≠ trening seed
- [ ] Opisati aux phase head
- [ ] Navesti DP 10k bez crop-a i DP 1k kao smoke run

**Rad i prijava**
- [ ] Springer šablon, ≤ 8 strana, engleski
- [ ] 4 figure iz stvarnih podataka
- [ ] Reference i DOI
- [ ] Autori, afilijacije, zahvalnica (dogovor sa mentorom)
- [ ] Anonimnost recenzije proverena u CFP-u
- [ ] HF repoi javni ili "on request"
- [ ] CMT prijava + sačuvana potvrda

---

## 11. Linkovi
- RAAD 2027: https://raad2027.org/for-authors/ · CMT: https://cmt3.research.microsoft.com/RAAD2027/
- Projekat: https://github.com/etf-robotics/etf_robotics_aic (ključni fajlovi: `scripts/il/path_planners/port_insertion.py`, `scripts/eval_demos.py`, `source/aic_task/.../port_insertion/specs.py`, `docs/04–07`)
- Teza: https://github.com/MihStev/DIPLOMSKI
- Checkpoint-i: https://huggingface.co/Mihajlo04/aic-port-insertion-policies
- Eval artefakti: https://huggingface.co/datasets/Mihajlo04/aic-port-insertion-eval
- Video uspešne DP epizode: https://youtu.be/SS5MC-dcSX4
