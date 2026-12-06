### ML SIMULATION & TECHNICAL ANALYSIS: SINGAPORE GRAND PRIX 2026

---

### 1. Stint Dynamics & Tire Management

*   **SHAP Feature Attributable Dynamics (`TireLife` & Compound Wear Mode):**
    *   The XGBoost model assigns high negative SHAP weighting to `TireLife` once past the initial 8–10 lap window under Singapore’s **mechanical wear profile**. 
    *   The circuit's heavy longitudinal braking and acceleration zones (Turns 1, 7, 14, and 16) induce severe traction-induced shear stress on the rear axle. 
    *   The model predicts a **bifurcated lap-time distribution**: a low-80s to low-90s window for cars in free air with optimal thermal management (e.g., Lando Norris at `89.592s`), contrasting against a high-97s to 98s cluster for cars suffering from thermal degradation in dirty air.

*   **Environmental & Microclimate Sensitivity (Track Temp, Humidity, Rain & Wind Risk):**
    *   **Track Temperature & Thermal Window:** Assuming conservative dry-weather baseline conditions with night-race track temperatures stabilizing around 33°C–36°C, surface degradation on the C4/C5 (or equivalent low-working-range) compounds is driven primarily by internal carcass heat accumulation rather than pure surface abrasion.
    *   **Ambient Humidity Effect:** High relative humidity (typically >75% in Singapore) density-penalizes convective cooling across the brake ducts and tyre bulk, accelerating surface blistering during extended traction events.
    *   **Rain Probability & Wind Risk:** With tropical microclimates carrying latent rain risks, the model heavily penalizes compounds run beyond their optimal operating window. Gusting street-canyon winds (10–15 km/h across the Esplanade drive) disrupt entry stability into Turn 8, forcing slight micro-lockups that spike localized tyre surface temperatures by +12°C to +15°C, triggering rapid degradation spikes captured by the `TireLife` decay curve.

*   **Strategy Engineering, Safety Car (80%) & Pit Loss Time (22.5s):**
    *   The standard **Medium $\rightarrow$ Hard (M $\rightarrow$ H)** strategy relies on stretching the Medium stint to Lap 20–24 before transitioning to the Hard compound. 
    *   With an **80% Safety Car (SC) probability** and a high green-flag **pit loss time of 22.5 seconds**, the ML model assigns massive structural value to *Stint Flexibility*. A cheap pit stop under SC/VSC conditions reduces effective pit loss from 22.5s down to ~13.5s (a ~9.0s net strategy gain).
    *   The model predicts that drivers stuck in traffic (ANT through GAS in the 97.4s–98.2s range) are forced into defensive lift-and-coast modes to protect rear tyre bulk temperatures, forfeiting undercut opportunities to preserve stint length in anticipation of a high-probability SC deployment.

```
Pace Delta Breakdown (XGBoost Prediction Output)
----------------------------------------------------------------------------------
Driver         Pred. Laptime (s)   Delta to P1    Operational State
----------------------------------------------------------------------------------
NOR (Lando Norris)      89.592s      [ baseline ]   Clean Air / Optimal Thermal Window
BOR (Gabriel Bortoleto) 90.977s       +1.385s       Low-Traffic / Out-of-Sequence
ALB (Alexander Albon)   91.142s       +1.550s       Clean Air / Low-Fuel Window
----------------------------------------------------------------------------------
ANT (Kimi Antonelli)    97.474s       +7.882s       Traffic Train / Thermal Limitation
RUS (George Russell)    97.641s       +8.049s       Traffic Train / High Wake Penalty
PIA (Oscar Piastri)     97.681s       +8.089s       Traffic Train / Brake Cooling Limit
LEC (Charles Leclerc)   97.698s       +8.106s       Traffic Train / Tyre Surface Overheat
VER (Max Verstappen)    97.910s       +8.318s       Traffic Train / Longitudinal Degradation
HAM (Lewis Hamilton)    98.120s       +8.528s       Traffic Train / Rear Axle Instability
GAS (Pierre Gasly)      98.243s       +8.651s       Traffic Train / Severe Dirty Air Trap
----------------------------------------------------------------------------------
```

---

### 2. Aerodynamic Efficiency & Car Performance

*   **`Aero_Profile` SHAP Dominance & Downforce Configuration:**
    *   `Aero_Profile` ranks as a primary driver of model lap-time variance. Marina Bay requires maximum aerodynamic downforce, but the efficiency metric is governed by *low-speed downforce stability* rather than absolute L/D (Lift-to-Drag) ratio.
    *   Norris’s predicted pace of **89.592s** relies on McLaren’s high-downforce floor platform remaining aerodynamically stable over low-speed bumps and kerbs. This maintains a stable pressure center during heavy braking, avoiding front-axle pitch sensitivity.

*   **Dirty Air Wake Penalty vs. Clean Air Run-Out:**
    *   The model exposes a sharp performance cliff between P3 (ALB at 91.142s) and P4 (ANT at 97.474s)—a delta of **~6.33 seconds**.
    *   This step-change is caused by the model's interaction logic between `GridPosition` and `Aero_Profile`:
        *   **Clean Air State (NOR, BOR, ALB):** Unsplit leading-edge vortices feed uninterrupted airflow to the underfloor diffusors and brake cooling ducts. Surface tyre temperatures remain inside the narrow optimal window (100°C–105°C), allowing full energy deployment on corner exits.
        *   **Dirty Air Trap (ANT to GAS):** Running within 1.5 seconds of a preceding car reduces downforce by up to 25–30% in low-speed corner entries. This loss of downforce causes front-end micro-sliding, spiking front-tyre surface temperatures and causing rear-wheel slip on traction. The model penalizes cars in this state by ~6.5 to 8.0 seconds per lap, simulating a high-fuel, thermal-management DRS train.

*   **Street Circuit Geometry & Kinetic Energy Recovery:**
    *   With 19 low-to-medium speed corners, street circuit wall proximity punishes aerodynamic instability on turn-in.
    *   Cars exhibiting high rear-axle lateral displacement in dirty air are modeled with conservative throttle trace profiles, reducing MGU-K energy harvesting efficiency. This results in reduced deployment capability at the end of the Raffles Boulevard acceleration zone.

---

### 3. Driver Performance Deltas

*   **Top-Tier Clean Air Drivers (NOR, BOR, ALB):**
    *   **NOR (89.592s):** Benefits from maximum positive SHAP contributions across `CleanAir_Delta`, `GridPosition`, and `Aero_Profile`. The model projects Norris to exploit optimal track position, bypassing the thermal degradation traps that affect the midfield.
    *   **BOR (90.977s) & ALB (91.142s):** Predicted to run in clear pockets of track—likely via alternative low-fuel qualifying simulations, early offset pit strategies, or clean track positioning. Their pace reflects uninhibited mechanical bite on corner exit, giving them a ~6.5-second advantage over the traffic group.

*   **The Dense Midfield/Traffic Group (ANT, RUS, PIA, LEC, VER, HAM, GAS):**
    *   **Tight Dispersion Window:** The lap times from P4 (ANT: `97.474s`) to P10 (GAS: `98.243s`) are compressed within just **0.769 seconds**.
    *   **Overtake Difficulty Weighting (80%):** Because overtaking is extremely difficult at Marina Bay, the XGBoost model assigns heavy feature importance to `GridPosition`. Track position dominance locks this cluster into a shared pace baseline governed by the slowest bottleneck car at the head of the train.
    *   **Individual Driver Adjustments:**
        *   **ANT (97.474s) & RUS (97.641s):** Leading the secondary group, Mercedes’ strong mechanical traction out of slow corners yields a slight ~0.2s advantage over Ferrari and Red Bull within dirty air.
        *   **PIA (97.681s) & LEC (97.698s):** Heavily impacted by wake-induced thermal limiting. Leclerc’s profile shows high sensitivity to front-tyre graining when following closely in sector 2.
        *   **VER (97.910s) & HAM (98.120s):** Penalized by elevated mechanical rear-tyre wear metrics and defensive cooling configurations, constraining their ability to push through the wake.
        *   **GAS (98.243s):** Sits at the floor of the traffic cluster, where maximum turbulent wake accumulation and brake thermal saturation limit performance under dry-weather street circuit conditions.