# RAAD 2027 — plan simulacionih eksperimenata (E1–E4)

Cilj: zatvoriti tri glavne rupe koje će recenzenti napasti:

1. „Kontakt“ na ulazu u port zaključujemo samo iz kinematike, sile ne merimo → **E1**.
2. Mehanizam (bočni pomeraj + kontakt → zastoj) je korelacija, nije dokazan → **E2**.
3. Jedan trening po konfiguraciji, varijansa između treninga nije merena → **E3**.
4. (Opciono) Rad daje samo dijagnozu, ne i rešenje → **E4**.

Rok za rad: **18. 1. 2027.** Realno: E1 + E2 sigurno, E3 verovatno, E4 samo ako sve ide glatko.

---

## 0. Pravila i priprema (pre bilo čega na dunavu)

### 0.1 Pravila
- Ništa ne pokrećemo dok Filip ne potvrdi da je GPU slobodan, ili da možemo da delimo GPU (eval troši ~6–10 GB VRAM, trening DP/ACT skoro ceo GPU). **Trening (E3, E4) samo uz izričito odobrenje**, jer zauzima 5090 satima.
- Ne diramo postojeće fajlove u `outputs/` (kanonske evaluacije i checkpoint-e). Sve novo ide u `outputs/raad2027/…`.
- Ne menjamo `eval_demos.py`, `collect_demos.py`, `specs.py` u mestu. Pravimo **nove fajlove** (`eval_raad.py`, `collect_demos_dart.py`) na posebnoj grani lab repoa.
- Na dunavu nema tmux-a. Duge poslove pokrećemo sa `docker exec -d …` ili `nohup … &`, a log pišemo u `~/raad_logs/`, ne u `outputs/` (container pravi direktorijume kao root).
- Desktop na dunavu ne otključavamo dok je Filip ulogovan. Sve preko SSH-a.

### 0.2 Priprema okruženja (≈ 30 min)
```bash
ssh dunav
cd ~/IsaacLab/etf_robotics_aic
git status                          # proveri da nema Filipovih necommitovanih izmena koje bismo pomešali
git switch -c raad2027-exp          # sopstvena grana; NE push bez dogovora sa labom
mkdir -p ~/raad_logs
docker ps                           # isaac-lab-base mora da radi; ako ne radi, pitaj Filipa pre nego što ga dižeš
nvidia-smi                          # ko još koristi GPU
```

### 0.3 Inventar checkpoint-a (zapiši tačne putanje u ovaj fajl)
Za svaku od 6 konfiguracija (ACT/DP × 1k/10k/30k) zapiši:
- putanju `…/checkpoints/last/pretrained_model` (ili konkretni step koji je korišćen u radu),
- `train_config.json` (kopiraj ga lokalno u `raad2027-paper/data/configs/<cfg>.json`; potreban je za E3),
- argumente kanonske evaluacije (pogledaj log ili `cmd` u `outputs/eval/<run>/`): da li je korišćen `--no_connector_retarget`, `--temporal_ensemble_coeff`, `--seed`, `--num_envs`.

| Konfiguracija | Checkpoint putanja | Kanonski eval dir | Napomena |
|---|---|---|---|
| ACT 1k  | | | |
| ACT 10k | | | |
| ACT 30k | `outputs/act_full_5090_run1/…` | `ACT_full/` | |
| DP 1k   | | | |
| DP 10k  | | | bez augmentacije |
| DP 30k  | `outputs/dp_phase_full_001/…` | `DP_full/` | |

### 0.4 Test reproduktivnosti (≈ 30–60 min) — radi PRVI
Pokreni originalni `eval_demos.py` za DP 30k, `--seed 0 --n_episodes 10`, sa istim argumentima kao kanonski eval. Uporedi `metrics.csv` sa prvih 10 redova kanonskog. 
- Isti ishodi → eval je determinističan, nove rezultate porediš sa kanonskim brojevima.
- Različiti → u svakom eksperimentu ponovo puštaš i **baseline** u istom batch-u (to je ionako uslov „3 s“ u E1), i porediš samo unutar iste serije.

Zapiši i **trajanje** ovog runa → iz njega računaš trajanje svih ostalih (50 epizoda ≈ 5 × ovo).

---

## E1 — Instrumentisana re-evaluacija: sila na zglobu + duži prag zastoja

**Pitanje:** Da li politika na ulazu stvarno pritiska port (kontakt), i da li je zastoj samo artefakt kriterijuma od 3 s?

### E1.1 Kod: `scripts/eval_raad.py` (kopija `eval_demos.py` + izmene)

1. **Override kriterijuma bez diranja `specs.py`.**
   `PortInsertionEnv.make()` sam pravi cfg preko `parse_env_cfg`. Dodaj u `env_wrapper.py` opcioni argument `cfg_hook: Callable | None = None` koji se pozove nad `cfg` pre `gym.make` (ili napravi cfg u skripti i prosledi). U hook-u:
   ```python
   cfg.terminations.failed_stationary.params["required_seconds"] = args.stationary_seconds
   cfg.episode_length_s = args.episode_length_s
   ```
   Novi argumenti: `--stationary_seconds` (default 3.0), `--episode_length_s` (default 120.0).
   Proveri na početku runa da je override prošao (odštampaj `env.unwrapped.cfg.terminations.failed_stationary.params`).

2. **Trag po koraku (trace) za svaku epizodu.** U petlji, iz pre-step `obs`, za svako okruženje čuvaj u bafer:
   - `t` (korak), `tip = obs["policy"]["eef_pos_b"]`, `tcp = obs["policy"]["tcp_pos_b"]`,
   - `entrance = obs["cheatcode"]["entrance_pos_b"]`, `seat = obs["cheatcode"]["seat_pos_b"]` (konstantni po epizodi, dovoljno jednom),
   - `wrench = obs["policy"]["wrist_wrench"]` (6, lokalni okvir `ati_tool_link`),
   - `action` (6, posle postprocesora — ono što ide u env).
   Kad se epizoda završi, snimi `traces/ep_{idx:04d}.npz` (float32). 50 epizoda × ~3600 koraka × ~25 brojeva ≈ 20 MB po runu — u redu.

3. **Okvir sile.** `wrist_wrench` je u **lokalnom okviru** `ati_tool_link`, ne u baznom. Dve opcije:
   - (preporučeno) uzmi i orijentaciju tog tela (`env.unwrapped.scene["robot"].data.body_quat_w[:, idx]` za `ati_tool_link`) i rotiraj silu u bazni okvir, pa projektuj na osu umetanja `axis = (seat − entrance)/‖·‖`. Tada imaš `F_axial` i `F_lateral` u N.
   - (brže) koristi `‖F‖` i oduzmi baseline (vidi tačku 4).
   Proveri predznak na jednoj uspešnoj epizodi: pri umetanju `F_axial` mora da skoči kad vrh uđe u port.

4. **Baseline sile u slobodnom prostoru.** Kabl i konektor daju statičku silu i bez kontakta. Za svaku epizodu uzmi srednju vrednost `wrench` u periodu kad je vrh > 80 mm od sedišta i brzina mala (ili prvih 1 s nakon reseta) i oduzmi je → `ΔF`.

5. **Nove kolone u `metrics.csv`** (na kraju epizode, računato iz trace-a, u trenutku zaustavljanja = poslednjih 0.5 s pre kraja):
   `stop_axial_mm, stop_lateral_mm, dF_axial_N, dF_norm_N, t_first_entrance_s, t_stop_s`
   gde je `axial = (seat − tip)·axis`, `lateral = ‖(tip − entrance) − ((tip − entrance)·axis)·axis‖`.

6. Sačuvaj kompletnu komandnu liniju u `eval_dir/cmd.txt` i `git rev-parse HEAD` u `eval_dir/commit.txt`.

### E1.2 Runovi

| # | Politika | `--stationary_seconds` | `--episode_length_s` | Epizode | Seed |
|---|---|---|---|---|---|
| E1-a | DP 30k  | 3  | 120 | 50 | 0 |
| E1-b | DP 30k  | 10 | 120 | 50 | 0 |
| E1-c | ACT 30k | 3  | 120 | 50 | 0 |
| E1-d | ACT 30k | 10 | 120 | 50 | 0 |
| E1-e (opc.) | DP 10k | 3 | 120 | 50 | 0 |

Ostali argumenti **identični kanonskom evalu** (isti `--no_connector_retarget` izbor, isti `--temporal_ensemble_coeff` za ACT). Bez `--save_videos` (štedi vreme); po potrebi 5 epizoda sa videom za ilustraciju.

Primer komande (posle prilagođavanja putanja):
```bash
docker exec -d -w /workspace/isaaclab isaac-lab-base bash -lc \
  "./isaaclab.sh -p etf_robotics_aic/scripts/eval_raad.py --headless --enable_cameras \
   --ckpt <DP30K_CKPT> --n_episodes 50 --seed 0 --num_envs <kao kanonski> \
   --stationary_seconds 10 --eval_dir etf_robotics_aic/outputs/raad2027/e1 \
   > /workspace/isaaclab/../raad_logs/e1b.log 2>&1"
```
(Proveri gde je `~/raad_logs` montiran u containeru; ako nije, loguj u `/tmp` u containeru i posle kopiraj.)

### E1.3 Dodatna kontrola iz demonstracija (radim lokalno, bez dunava)
Dataset već ima `wrist_wrench` (indeksi 44:50 u stanju od 56). Proširujem `m2_demo_phase_analysis.py`: profil `ΔF` u zavisnosti od rastojanja do sedišta. Očekujemo skok sile baš na ~45 mm (ulaz) → nezavisna potvrda da je to kontakt, i referentna veličina sile s kojom porediš E1.

### E1.4 Analiza i šta pišemo
- Za neuspehe DP 30k u pojasu ulaza: raspodela `dF_axial` vs. raspodela u slobodnom prostoru i vs. demonstracije na ulazu.
- Uspešnost i ishodi 3 s vs. 10 s (Wilson CI).

| Ishod | Kako ulazi u rad |
|---|---|
| `dF_axial` jasno > 0 kod zastoja na ulazu | ograničenje „contact inferred from kinematics“ se briše; u 5.2 dodaj rečenicu + broj (medijana N) |
| 10 s ne menja uspešnost (u okviru CI) | zastoj nije artefakt kriterijuma — jedna rečenica u 4 (Evaluation) |
| 10 s značajno podiže uspešnost | ozbiljan nalaz: politika „guranjem“ ponekad prođe → prijaviti oba broja, prepraviti 5.1/6 |
| Nema sile pri zastoju | mehanizam „pritiska front porta“ je pogrešan → hitno javi, menja se diskusija |

**Trajanje:** 4–5 runova × (trajanje iz 0.4 × 5). Grubo pola dana do jedan dan.

---

## E2 — Intervencija: ispravka bočnog pomeraja pre ulaza (kauzalni test)

**Pitanje:** Ako uklonimo samo bočni pomeraj neposredno pre kontakta, da li DP onda uspeva? Ako da → bočni pomeraj je **uzrok** zastoja, ne samo korelacija.

### E2.1 Okidač (trigger)
Prvi korak u epizodi kad važi oba:
- vrh je prešao ravan „iznad ulaza“: `axial ≤ d_entrance + 50 mm` (≈ 95 mm od sedišta; tačna vrednost: `‖seat − entrance‖ + 0.05`),
- `lateral > 2 mm` (ako je već poravnat, ne intervenišemo; zabeleži da intervencije nije bilo).
Okidač se aktivira najviše jednom po epizodi. Zabeleži `trigger_step`, `lateral_at_trigger` u `metrics.csv`.

### E2.2 Tri uslova (`--intervention {none,lateral_fix,sham,oracle_takeover}`)

1. **`lateral_fix`** (glavni uslov): na okidaču politika se pauzira; skripta vodi TCP po kvintnom profilu (isti `10τ³−15τ⁴+6τ⁵`) za `T = 1.0 s` do cilja `tcp + (proj_na_osu(tip) − tip)`, tj. pomera vrh na osu **na istoj aksijalnoj visini**, orijentacija nepromenjena. Akcije preko `env.tcp_goal_to_action(goal_pos, goal_quat, obs)`. Zatim vraća kontrolu politici.
2. **`sham`** (kontrola): isto pauziranje i isti trajanje 1.0 s, ali cilj = trenutna poza (nulta ispravka). Isključuje objašnjenje „pomoglo je samo zaustavljanje / reset reda akcija“.
3. **`oracle_takeover`** (gornja granica): na okidaču `PortInsertionPlanner(standoff_m=0.05, approach_jitter_m=0.0)` + `PortInsertionExecutor`, `executor.reset_plan(env_ids, obs)` za to okruženje, i orakl vodi do kraja. Pokazuje da su stanja do kojih politika stigne izvodljiva (ako i orakl tu pada — problem je fizika/kabl, ne politika).
   - Proveri da planer polazi od **trenutne** poze (`eef_pos_b`, `tcp_pos_b` iz obs) — po kodu da.

**Važno za povratak kontrole politici (1 i 2):**
- DP: posle intervencije pozovi `policy.reset()` za to okruženje? `policy.reset()` resetuje redove za sva okruženja → koristi `--num_envs 1` za E2 (jednostavnije i čistije), ili ručno očisti `policy._queues` samo za taj indeks.
- ACT sa temporal ensembling-om: isto, `policy.reset()` (resetuje ensembler). Sa `--num_envs 1` nema problema.
- Isti `policy.reset()` radi i u `sham` → poštena kontrola.
- Tokom intervencije stationary kriterijum može da okine (1 s mirovanja je < 3 s, OK, ali proveri).

### E2.3 Runovi (`--num_envs 1`, seed 0, isti port poze kao kanonski)

| # | Politika | Uslov | Epizode |
|---|---|---|---|
| E2-a | DP 30k  | none (baseline, isti kod) | 50 |
| E2-b | DP 30k  | lateral_fix | 50 |
| E2-c | DP 30k  | sham | 50 |
| E2-d | DP 30k  | oracle_takeover | 50 |
| E2-e | ACT 30k | lateral_fix | 50 |
| E2-f | ACT 30k | sham | 50 |

Ako je vreme kratko: prioritet b > c > a > d > e,f. (a se može zameniti sa E1-a ako je eval determinističan.)

### E2.4 Analiza i šta pišemo
Tabela: uslov → uspešnost [Wilson CI], udeo zastoja na ulazu, medijana bočnog pomeraja pri zastoju. Fisher exact test b vs. c.

| Ishod | Interpretacija |
|---|---|
| b ≫ c ≈ a (DP) | **kauzalno**: bočni pomeraj pri dolasku je uzrok; najjači rezultat rada → nova sekcija 5.4 „Intervention“ i rečenica u apstraktu |
| b ≈ c ≈ a | politika ne zna da umetne ni kad je poravnata → problem je sama faza umetanja (open-loop guranje), ne poravnanje; diskusija se pomera ka zatvorenoj petlji / sili |
| d nisko | stanja politika su fizički teška (kabl, orijentacija) → proveri orijentacionu grešku, dodaj u ograničenja |
| ACT: b nisko | potvrđuje da ACT greši i dublje (promašuje otvor), drugačiji mod otkaza nego DP |

**Trajanje:** 6 runova × 50 epizoda sa 1 okruženjem — izmeri u E2-a; ako je presporo, smanji na 30 epizoda za c, e, f.

---

## E3 — Dodatni seed-ovi treninga (varijansa između treninga)

**Pitanje:** Da li su razlike ACT vs. DP i trend sa veličinom dataseta veće od varijanse između treninga?

### E3.1 Pravila
- Konfiguracija **identična** originalnoj — uzmi `train_config.json` postojećeg checkpoint-a i menjaj **samo** `seed` (original 1000 → novi 1001, 1002) i `output_dir`.
- DP 10k originalno nema augmentaciju — **zadrži tako** (reprodukujemo ono što je u radu; konfund je već naveden).
- Pre pokretanja proveri tačnu sintaksu `--seed` i `--dataset.episodes` u lerobot-u (iz sačuvanog configa).

### E3.2 Redosled i procena trajanja (RTX 5090, iz docs/04: DP 200k ≈ 8 h, ACT 512k ≈ 16 h)

| Prioritet | Run | Steps | Procena |
|---|---|---|---|
| 1 | DP 10k seed 1001 | 66k | ≈ 2.7 h |
| 1 | DP 10k seed 1002 | 66k | ≈ 2.7 h |
| 2 | ACT 10k seed 1001 | 169k | ≈ 5.3 h |
| 2 | ACT 10k seed 1002 | 169k | ≈ 5.3 h |
| 3 | DP 30k seed 1001 | 200k | ≈ 8 h |
| 3 | DP 30k seed 1002 | 200k | ≈ 8 h |
| — | ACT 30k dodatni seed-ovi | 512k | 16 h svaki — preskačemo (najskuplje, a ne menja zaključak) |

Ukupno prioritet 1–2: ≈ 16 h GPU-a; sa 3: ≈ 32 h. Pokretati preko noći, jedan po jedan, nikad dva treninga paralelno.

Primer (DP 10k; prepiši ostale flagove iz `train_config.json`):
```bash
docker exec -d -w /workspace/isaaclab isaac-lab-base bash -lc \
  "./isaaclab.sh -p etf_robotics_aic/scripts/train_dp_demos.py \
   <svi flagovi iz train_config.json originalnog DP 10k> \
   --seed=1001 --output_dir=etf_robotics_aic/outputs/raad2027/dp10k_s1001 \
   --wandb.enable=false > /tmp/raad_dp10k_s1001.log 2>&1"
```
Napredak: `training_status.py --run raad2027/dp10k_s1001`.

### E3.3 Evaluacija novih checkpoint-a
Svaki novi checkpoint: `eval_raad.py`, 50 epizoda, seed 0, `--stationary_seconds 3` (isti protokol kao tabela u radu) → automatski dobijaš i lokalizaciju zastoja i silu.

### E3.4 Šta pišemo
- U tabeli uspešnosti: za konfiguracije sa 3 treninga → srednja vrednost ± std preko treninga (i dalje Wilson CI po treningu u dodatku/tekstu).
- Rečenica „variance across training runs is not measured“ → zameni sa „three training seeds for …; the spread across seeds is X pp“.
- Proveri da li se nalaz „DP 30k staje na ulazu u ~77 %“ drži i za nove seed-ove 10k (trend).

---

## E4 (opciono) — Demonstracije sa ubačenim bočnim greškama (DART-stil)

**Uslov za start:** E1 i E2 završeni i E2 pokazuje b ≫ c, najkasnije do ~6. 1. Inače E4 ide u „future work“.

### E4.1 Ideja
Orakl je u vremenu open-loop, ali njegova akcija je `clip((target − current)/scale)`, tj. **sama ispravlja** odstupanje od cilja. Zato:
- izvršena akcija = oraklova akcija + bočni šum (⟂ osi umetanja), aktivan od početka ALIGN faze do `axial ≤ d_entrance + 5 mm`, zatim isključen;
- u dataset upisujemo **čistu oraklovu akciju** (labelu), ne izvršenu.
Tako demonstracije sadrže stanja sa bočnim pomerajem 2–8 mm tik pred ulazom i akcije koje ih ispravljaju.

### E4.2 Kod: `scripts/collect_demos_dart.py`
- Kopija `collect_demos.py`. Šum: Ornstein–Uhlenbeck u ravni ⟂ ose, σ birati tako da je bočni pomeraj na ulazu ~2–8 mm (kalibriši na 20 epizoda i izmeri).
- **Proveri u `il/writer.py`** koju akciju upisuje u kolonu `action` i u poslednjih 6 elemenata stanja (`actions` = prethodna akcija). Labela mora biti čista oraklova; „prethodna akcija“ u stanju neka bude **izvršena** (to politika vidi u evaluaciji).
- Writer već odbacuje neuspele epizode — zadrži; zabeleži procenat odbačenih (ako je velik, šum je prejak).
- Novi dataset u `datasets/port_insertion/raad_dart_<timestamp>/`, ne dirati 001.

### E4.3 Trening i poređenje
- **DP-mix 10k**: 5k epizoda originalnog (prvih 5000) + 5k DART, isti config kao DP 10k (66k steps). Poređenje sa DP 10k (seed 1000/1001/1002 iz E3) — isti broj epizoda, ista dužina treninga.
- Spajanje dva LeRobot dataseta: proveri da lerobot verzija podržava više `root`-ova; ako ne, napravi spojeni dataset skriptom (meta/episodes re-indeksirati) — ovo je najrizičniji deo, rezervisati pola dana.
- Eval: `eval_raad.py`, 50 epizoda, seed 0.

### E4.4 Šta pišemo
Ako DP-mix > DP 10k: kratka sekcija „Error injection“ + rečenica u apstraktu („…and injecting lateral errors before contact raises success from X to Y“). Ako ne: jedna rečenica u diskusiji, ili izostaviti.

**Trajanje:** kod 0.5–1 dan, prikupljanje (izmeriti), trening ≈ 2.7 h, eval ≈ pola dana.

---

## E5 — Lokalni zadaci (ja, bez dunava)

- [x] E1.3 (28. 12.): `scripts/e1_demo_force.py`, 30232 epizode. Na 45–46 mm |ΔF| medijana 44 N (IQR 25–65), 3 N na 47–50 mm, ~1 N na 60–70 mm; 86 % epizoda > 10 N na ulazu; posle sedanja ~9 N. Osa umetanja u TCP okviru ≈ (0, −0.30, 0.95). Referenca za E1: zastoj politike na ulazu sa |ΔF| reda desetina N = kontakt.
- [ ] Skripte za analizu E1/E2/E3: čitaju `metrics.csv` + `traces/*.npz`, prave tabele i slike za rad (`scripts/e1_force.py`, `scripts/e2_intervention.py`, `make_tables.py` dopuna za seed-ove).
- [ ] Slika 1 (scena + šema faza sa ulazom na 44.9 mm).
- [ ] Regenerisati `rez_ecdf_dmin_en.pdf` sa `pdf.fonttype=42`.
- [ ] Ubacivanje rezultata u rad i rezanje da ostane 8 strana.

---

## Prenos rezultata nazad (posle svakog eksperimenta)

Sa svog računara (PowerShell):
```powershell
New-Item -ItemType Directory -Force "raad2027-paper\data\e1"
scp -r "dunav:~/IsaacLab/etf_robotics_aic/outputs/raad2027/e1/*" "raad2027-paper\data\e1\"
```
Kopiramo samo `metrics.csv`, `cmd.txt`, `commit.txt`, `traces/` (ne checkpoint-e, ne video). Za E3 i `train_config.json` novih runova.

---

## Raspored (predlog)

| Datum | Dunav | Lokalno |
|---|---|---|
| 29. 12. | 0.2–0.4 (priprema, inventar, test reproduktivnosti) | E1.3 sila iz demonstracija |
| 29.–30. 12. | pisanje `eval_raad.py` (E1 + E2 u istoj skripti), probni run 5 epizoda | analiza skripte |
| 30.–31. 12. | E1 runovi; noću E3 DP 10k ×2 (uz odobrenje) | |
| 1.–3. 1. | E2 runovi; noću E3 ACT 10k ×2 | analiza E1, slika 1 |
| 4.–5. 1. | evaluacija E3 checkpoint-a; noću E3 DP 30k ×2 (opc.) | analiza E2 |
| 6. 1. | **odluka o E4** | |
| 6.–11. 1. | E4 (ako ide) ili dodatne epizode za uži CI | upis rezultata u rad |
| 12.–16. 1. | — (rezerva) | finalizacija, rezanje na 8 strana, provera s mentorom |
| 17. 1. | — | predaja (dan rezerve) |

## Prostor u radu (8 strana)

Trenutno je rad pun. Za nove rezultate:
- E1: 1–2 rečenice + broj u 5.2, rečenica u 4. Ne treba nova slika.
- E2: mala tabela (4 reda) kao nova 5.4, ~1/4 strane.
- E3: kolona/± u postojećoj tabeli, bez dodatnog prostora.
- Slika 1: ~1/3 strane.
Da bi stalo: slika 5.2 na jednu manju sliku (samo M3, ECDF u tekst ili izbaciti), sabiti 5.3 i diskusiju za ~10 redova.

## Rizici

| Rizik | Šta radimo |
|---|---|
| GPU zauzet (Filip) | eval deli GPU ako ima VRAM-a; trening samo kad je slobodan — dogovori termine (noći) |
| Eval nije determinističan | baseline u istoj seriji (E1-a, E2-a) |
| Override kriterijuma ne prolazi kroz `parse_env_cfg` | štampaj params na startu; ako ne prolazi, napravi poseban gym ID registrovan u `eval_raad.py` |
| Okvir sile pogrešan | proveri na uspešnoj epizodi i na demonstracijama (E1.3) pre analize |
| E2 sa `num_envs 1` sporo | smanji c/e/f na 30 epizoda |
| Spajanje dataseta u E4 | ako ne radi za pola dana, E4 → future work |
