# Why Recallens missed: error analysis

Every miss from the latest held-out runs, sorted into one cause each. The matching step was re-run on the AI's saved readings of each photo (no new AI calls), using the current rulebook.

## Label photos: 24 misses out of 50 recalled products

| Cause | Misses |
|---|---|
| Photo showed no code the AI could read | 12 |
| Notice lists no model number or UPC to compare against | 5 |
| Right recall found, but another recall ranked above it | 3 |
| Flagged a different recall | 2 |
| Recall not in the rulebook yet | 2 |

How legible the AI said the missed photos were: partial 10, unreadable 9, clear 5.

**False alarms:** 1/40 ordinary labels.
- `nameplates-a-plate-492080544-jpg.jpg` was flagged as *BISSELL Recalls Multi Reach Hand and Floor Vacuum Cleaners Due to Fire Hazard* (matches except unreadable characters: '19??' vs '1985').

### Each label miss

| Recall | Cause | What the AI read | Legibility |
|---|---|---|---|
| Yamaha Recalls Model Year 2017-2024 Golf Car Vehicles Due to Risk of S | Right recall found, but another recall ranked above it | nothing | partial |
| Le Hao Tool Recalls Pressure Washers Due to Serious Risk of Injury or  | Photo showed no code the AI could read | nothing | partial |
| Nazzaro Recalls Children Bowling Pin Sipper Cups Due to Risk of Lead P | Notice lists no model number or UPC to compare against | R0164 | partial |
| Sweet Cubby Recalls Children's Loungewear Sets Due to Risk of Serious  | Photo showed no code the AI could read | nothing | partial |
| OeyUoc Pool Drain Covers Recalled Due to Risk of Serious Injury or Dea | Flagged a different recall | OY-WG1048E-1P, WG1048, SP1030 | partial |
| Currey & Company Recalls Electra Chandeliers Due to Impact Injury Haza | Photo showed no code the AI could read | nothing | unreadable |
| Prepared Hero Recalls Fire Spray Canisters Due to Risk of Serious Inju | Notice lists no model number or UPC to compare against | Production Date:09/2024, Expiration Date:09/2029, OT600 6624 | partial |
| YITA Recalls Multiple Brands of Dressers Due to Risk of Serious Injury | Notice lists no model number or UPC to compare against | FTBFSD-0162 | clear |
| Deale International Recalls CasaClean Handheld Steamers Due to Risk of | Photo showed no code the AI could read | nothing | unreadable |
| Zazaba International Recalls Grão de Gente Baby Nests Due to Suffocati | Flagged a different recall | nothing | clear |
| AMX Global Recalls Portable Folding Stadium Seats Due to Fall and Inju | Notice lists no model number or UPC to compare against | 05/2022 | partial |
| Igloo Recalls More Than One Million 90 Quart Rolling Coolers Due to Fi | Recall not in the rulebook yet | 23 (year) with arrow pointing to 10 (month) | clear |
| Vive Health Recalls Adult Portable Bed Rails Due to Risk of Serious In | Photo showed no code the AI could read | nothing | unreadable |
| JAKKS Pacific Recalls Children's Mario Kart Ride-On Racer Car Toys Due | Notice lists no model number or UPC to compare against | 0863VE01, 41401 | partial |
| MaxKare Electric Blankets Recalled Due to Burn and Fire Hazards; Manuf | Photo showed no code the AI could read | nothing | unreadable |
| Outdoor Master Children's and Youth Helmets Recalled Due to Risk of Se | Photo showed no code the AI could read | nothing | unreadable |
| LED Gloves Recalled Due to Risk of Serious Injury or Death from Batter | Photo showed no code the AI could read | nothing | clear |
| Three-Wheeled Children's Scooters Recalled Due to Fall Hazard; Importe | Photo showed no code the AI could read | nothing | unreadable |
| Sanven Technology Recalls Vevor Baby Swings Due to Risk of Serious Inj | Right recall found, but another recall ranked above it | nothing | partial |
| BenQ America Recalls GV31 Portable Projectors Due to Risk of Serious I | Photo showed no code the AI could read | nothing | unreadable |
| Aiper Seagull Pro Cordless Robotic Pool Vacuum Cleaners Recalled Due t | Right recall found, but another recall ranked above it | Seagull Pro, 61Y34342311924, 2304 | clear |
| Bearlala Baby Loungers Recalled Due to Risk of Serious Injury or Death | Photo showed no code the AI could read | nothing | partial |
| ANNQUAN Brand Power Strips Recalled Due to Risk of Serious Injury or D | Photo showed no code the AI could read | nothing | unreadable |
| LG Recalls Electric Ranges Due to Fire Hazard | Recall not in the rulebook yet | nothing | unreadable |

## No-label photos: 41 misses out of 63 scored recalled products

37 more photos crashed instead of being scored (the AI's reply was cut off). Those are left out of every number here.

| Cause | Misses |
|---|---|
| Image search didn't put the right recall in the shortlist of 6 | 32 |
| Flagged a different recall | 5 |
| Right recall was in the shortlist, but the AI wasn't confident enough to say so | 4 |

Where the right recall sat in the image-search shortlist (1 = closest look-alike): #1: 17, #2: 2, #3: 3, #4: 1, #5: 2, #6: 2; not in the shortlist: 36.

**False alarms:** 0/87 ordinary products.
