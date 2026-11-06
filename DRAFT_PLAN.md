# AUTOBOTS Draft Plan - KMI League 2026 Auction (Fri Sep 4, 10:00 CDT)

**Format**: 10 teams, $200, 16 roster spots (QB RB RB WR WR TE FLEX DST K + 7 bench) + IR. Full PPR, 4-pt pass TD. 8 of 10 make playoffs, so ceiling beats floor: the regular season is a formality, the roster must win three weeks in December.

## Room read (from 2024 and 2025 auctions)

- Top-6 players go for 15-25% over fair value ($80-82 for the #1 RB, $60-70 for #3-6). From rank 8 down the room pays roughly fair value; $1 players are 33% of the pool.
- WR spend runs 42-48% of all dollars, RB 37-38%. Elite TE gets paid (Bowers $46, McBride $41, LaPorta $32). QB was cheap in 2024 ($130 total) but 2025 saw Lamar $70, Allen $56, Hurts $52.
- Stars-and-scrubs is common (Doug: three $56-59 players then $7 max; Luai: $71+$69). It won in 2024 (Doug) and cratered in 2025 (Doug 2-10, Luai 8-5).
- The champions: 2024 Doug ($65 Hill, $35 MHJ, $29 Henry), 2025 Vince ($52 Hurts, $44 London, $28 JSN, $24 Kittle). Balanced 4-stud builds finished top 3 both years (Akhil, Vincent).

## Strategy

1. **Do not chase the top 6.** Let the room pay $75+ for Gibbs, Bijan, CMC, Chase, Nacua, JSN. Bid to fair value plus 8% and stop. If one falls to fair value (a cold room early), take him: that is the only time elite money is good money.
2. **Buy the rank 7-25 band hard.** Taylor, St. Brown, Achane, Cook, Jefferson, Lamb, Henry, Barkley, Jeanty, Chase Brown, Love, Walker, Hampton, Hall, London. Target three of these at $35-55 for about $130 total. This is where the room's prices match value.
3. **Nominate the room's money away.** Early nominations: elite players I don't want (Bijan, CMC, Chase) and the players Doug and Joe overpaid last year (Doug: Nacua/Lamb/Jeanty; Joe: A.J. Brown/Chase Brown/Hampton). Nominate top QBs (Allen, Lamar) and Bowers early so QB/TE money leaves the room.
4. **QB late and cheap.** Cap $22 on Allen-tier, target Maye/Hurts/Daniels/Mayfield at $8-14, or a $3-5 QB2 platoon. Never two QBs over $5.
5. **TE**: McBride or Bowers only at $32 or less (value $30). Otherwise Loveland/Warren at $10-16, or punt to a $2 tier.
6. **Endgame**: reserve exactly $1 per open slot. With 9 spots left and $22, that is $13 of real bullets for two upside RBs. K and DST at $1 in the last 15 nominations; never above $2.
7. **Inflation tracking**: after every sale recompute remaining money vs remaining fair value. If the room is 10% hot, my max bids drop; if cold, raise them. The engine does this automatically.

## Budget shape

- **core_3** ($130): three players from fair-value ranks 5-25; each $35-55. Prefer RB/WR studs; one may be an elite TE (McBride/Bowers) if under $32.
- **mid_4** ($48): four players in the $8-16 band: high-floor WR3/RB3, QB (Maye/Hurts/Daniels tier at <=$14), second TE only if <=$3.
- **fill_9** ($22): nine roster spots at $1-4: upside RBs (handcuffs to studs the room bought), rookie WRs, K and DST at $1-2 in the final 15 nominations.

## Rails (hard-coded in the engine)

- max_single_bid: 80
- reserve_per_open_slot: 1
- k_dst_cap: 2
- qb_cap: 22
- te_cap_non_elite: 8

## Manager profiles

- **Nick Chudzik**: 2024: #5 (6-8), top buys [(55, 'Breece Hall'), (49, 'Jonathan Taylor'), (19, 'Jalen Hurts')]; 2025: #4 (6-7), top buys [(72, 'Saquon Barkley'), (25, 'Kenneth Walker III'), (22, 'Courtland Sutton')]
- **Charlie Ahmer**: 2024: #8 (5-9), top buys [(50, 'Saquon Barkley'), (29, 'Travis Kelce'), (25, 'Chris Olave')]; 2025: #9 (3-10), top buys [(49, 'Malik Nabers'), (47, 'Derrick Henry'), (30, 'Kyren Williams')]
- **Vincent Divenere**: 2024: #6 (7-7), top buys [(81, 'Christian McCaffrey'), (30, 'Deebo Samuel Sr.'), (25, 'Cooper Kupp')]; 2025: #3 (10-3), top buys [(60, 'Justin Jefferson'), (46, 'Jonathan Taylor'), (40, 'Davante Adams')]
- **Akhil Ghosh**: 2024: #3 (12-2), top buys [(47, 'Puka Nacua'), (43, 'Jahmyr Gibbs'), (38, 'Kyren Williams')]; 2025: #2 (10-3), top buys [(47, 'Josh Jacobs'), (25, 'DK Metcalf'), (24, 'Marvin Harrison Jr.')]
- **Bilal Qureshi**: 2024: #10 (3-11), top buys [(82, 'Bijan Robinson'), (70, 'CeeDee Lamb'), (24, 'Mike Evans')]
- **Joe Bajo**: 2024: #2 (9-5), top buys [(36, 'Isiah Pacheco'), (32, 'Sam LaPorta'), (31, 'Davante Adams')]; 2025: #11 (4-9), top buys [(46, 'A.J. Brown'), (43, 'Chase Brown'), (33, 'Omarion Hampton')]
- **phil bajo**: 2024: #9 (6-8), top buys [(54, 'Amon-Ra St. Brown'), (49, 'A.J. Brown'), (31, 'Malik Nabers')]; 2025: #6 (7-6), top buys [(46, 'Bucky Irving'), (46, 'Brock Bowers'), (41, "De'Von Achane")]
- **James Leonard**: 2024: #4 (8-6), top buys [(61, "Ja'Marr Chase"), (42, 'Garrett Wilson'), (39, 'Travis Etienne Jr.')]
- **Doug Marcis**: 2024: #1 (8-6), top buys [(65, 'Tyreek Hill'), (35, 'Marvin Harrison Jr.'), (29, 'Derrick Henry')]; 2025: #10 (2-10), top buys [(59, 'Puka Nacua'), (58, 'CeeDee Lamb'), (56, 'Ashton Jeanty')]
- **Ian Cummings**: 2024: #7 (6-8), top buys [(64, 'Justin Jefferson'), (29, 'Michael Pittman Jr.'), (24, 'Rachaad White')]; 2025: #8 (6-7), top buys [(56, 'Josh Allen'), (32, 'Tee Higgins'), (26, 'James Cook III')]
- **Vince Parcelli**: 2025: #1 (10-3), top buys [(52, 'Jalen Hurts'), (44, 'Drake London'), (28, 'Jaxon Smith-Njigba')]
- **Jack Boesen**: 2025: #13 (4-9), top buys [(70, 'Lamar Jackson'), (49, 'Amon-Ra St. Brown'), (45, 'Nico Collins')]
- **Luai Musleh**: 2025: #7 (8-5), top buys [(71, 'Bijan Robinson'), (69, "Ja'Marr Chase"), (34, 'Jayden Daniels')]
- **Lily Kraus**: 2025: #5 (11-2), top buys [(60, 'Jahmyr Gibbs'), (44, 'Brian Thomas Jr.'), (41, 'Trey McBride')]
- **Ashton Stoelk**: 2025: #12 (3-10), top buys [(80, 'Christian McCaffrey'), (33, 'Tyreek Hill'), (31, 'Joe Burrow')]

## Value board (fair = our value, expect = what this room pays, max = our ceiling before inflation)

| # | Player | Pos | Tm | Bye | Proj | AAV | Fair | Expect | Max | Inj |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Jahmyr Gibbs | RB | DET | 6 | 355 | 70.77 | $67 | $75 | $72 |  |
| 2 | Bijan Robinson | RB | ATL | 11 | 345 | 68.4 | $64 | $72 | $69 |  |
| 3 | Christian McCaffrey | RB | SF | 8 | 334 | 56.5 | $58 | $65 | $63 | QUESTIONABLE |
| 4 | Puka Nacua | WR | LAR | 11 | 339 | 60.19 | $55 | $62 | $59 | QUESTIONABLE |
| 5 | Ja'Marr Chase | WR | CIN | 6 | 330 | 63.05 | $53 | $59 | $57 | QUESTIONABLE |
| 6 | Jonathan Taylor | RB | IND | 13 | 308 | 58.83 | $52 | $58 | $56 |  |
| 7 | Jaxon Smith-Njigba | WR | SEA | 11 | 322 | 60.07 | $50 | $52 | $54 |  |
| 8 | De'Von Achane | RB | MIA | 6 | 295 | 49.18 | $47 | $49 | $51 |  |
| 9 | Amon-Ra St. Brown | WR | DET | 6 | 307 | 57.86 | $45 | $47 | $49 |  |
| 10 | James Cook III | RB | BUF | 7 | 284 | 54.52 | $45 | $47 | $49 |  |
| 11 | Justin Jefferson | WR | MIN | 6 | 293 | 50.86 | $41 | $43 | $44 |  |
| 12 | CeeDee Lamb | WR | DAL | 14 | 289 | 51.22 | $40 | $42 | $43 |  |
| 13 | Chase Brown | RB | CIN | 6 | 274 | 44.22 | $40 | $40 | $43 |  |
| 14 | Ashton Jeanty | RB | LV | 13 | 269 | 37.66 | $37 | $37 | $40 | QUESTIONABLE |
| 15 | Kenneth Walker III | RB | KC | 5 | 268 | 36.71 | $37 | $37 | $40 |  |
| 16 | Saquon Barkley | RB | PHI | 10 | 260 | 48.18 | $36 | $36 | $39 |  |
| 17 | Drake London | WR | ATL | 11 | 278 | 37.14 | $35 | $35 | $38 |  |
| 18 | Derrick Henry | RB | BAL | 13 | 259 | 43.42 | $35 | $35 | $38 |  |
| 19 | Omarion Hampton | RB | LAC | 7 | 255 | 43.42 | $34 | $34 | $37 |  |
| 20 | Jeremiyah Love | RB | ARI | 14 | 258 | 33.55 | $33 | $33 | $36 | QUESTIONABLE |
| 21 | Breece Hall | RB | NYJ | 13 | 257 | 25.59 | $31 | $31 | $33 | QUESTIONABLE |
| 22 | Javonte Williams | RB | DAL | 14 | 246 | 27.7 | $29 | $29 | $31 |  |
| 23 | A.J. Brown | WR | NE | 11 | 251 | 37.46 | $27 | $27 | $29 |  |
| 24 | Trey McBride | TE | ARI | 14 | 244 | 33.92 | $27 | $27 | $29 |  |
| 25 | Kyren Williams | RB | LAR | 11 | 236 | 26.57 | $27 | $27 | $29 |  |
| 26 | Nico Collins | WR | HOU | 8 | 248 | 33.32 | $25 | $25 | $27 |  |
| 27 | Brock Bowers | TE | LV | 13 | 237 | 33.71 | $25 | $25 | $27 |  |
| 28 | Josh Allen | QB | BUF | 7 | 347 | 39.42 | $24 | $24 | $26 |  |
| 29 | Rashee Rice | WR | KC | 5 | 246 | 29.25 | $24 | $24 | $26 |  |
| 30 | Chris Olave | WR | NO | 8 | 246 | 29.79 | $24 | $24 | $26 |  |
| 31 | Garrett Wilson | WR | NYJ | 13 | 245 | 23.17 | $23 | $23 | $25 |  |
| 32 | DeVonta Smith | WR | PHI | 10 | 243 | 23.65 | $23 | $23 | $25 |  |
| 33 | George Pickens | WR | DAL | 14 | 239 | 30.17 | $23 | $23 | $25 |  |
| 34 | Quinshon Judkins | RB | CLE | 11 | 224 | 18.05 | $23 | $23 | $25 |  |
| 35 | Malik Nabers | WR | NYG | 8 | 238 | 27.3 | $22 | $22 | $24 | QUESTIONABLE |
| 36 | Travis Etienne Jr. | RB | NO | 8 | 224 | 21.68 | $22 | $22 | $24 |  |
| 37 | Zay Flowers | WR | BAL | 13 | 238 | 20.32 | $21 | $21 | $23 | QUESTIONABLE |
| 38 | Tetairoa McMillan | WR | CAR | 5 | 236 | 19.95 | $21 | $21 | $23 |  |
| 39 | Bucky Irving | RB | TB | 10 | 213 | 14.3 | $19 | $19 | $21 |  |
| 40 | Ladd McConkey | WR | LAC | 7 | 226 | 20.59 | $18 | $18 | $19 |  |
| 41 | Emeka Egbuka | WR | TB | 10 | 226 | 20.63 | $18 | $18 | $19 | QUESTIONABLE |
| 42 | D'Andre Swift | RB | CHI | 10 | 207 | 16.6 | $18 | $18 | $19 | QUESTIONABLE |
| 43 | Cam Skattebo | RB | NYG | 8 | 207 | 18.3 | $17 | $17 | $18 |  |
| 44 | Davante Adams | WR | LAR | 11 | 222 | 17.53 | $16 | $16 | $17 |  |
| 45 | Tee Higgins | WR | CIN | 6 | 221 | 16.65 | $16 | $16 | $17 | QUESTIONABLE |
| 46 | Colston Loveland | TE | CHI | 10 | 208 | 18.54 | $16 | $16 | $17 |  |
| 47 | Terry McLaurin | WR | WSH | 7 | 220 | 11.38 | $15 | $15 | $16 |  |
| 48 | Jaylen Waddle | WR | DEN | 10 | 217 | 16.52 | $15 | $15 | $16 |  |
| 49 | David Montgomery | RB | HOU | 8 | 201 | 12.4 | $15 | $15 | $16 |  |
| 50 | Drake Maye | QB | NE | 11 | 320 | 16.33 | $14 | $14 | $15 |  |
| 51 | Lamar Jackson | QB | BAL | 13 | 316 | 24.15 | $14 | $14 | $15 |  |
| 52 | Luther Burden III | WR | CHI | 10 | 216 | 8.9 | $14 | $14 | $15 | QUESTIONABLE |
| 53 | Rhamondre Stevenson | RB | NE | 11 | 202 | 6.78 | $14 | $14 | $15 |  |
| 54 | Jalen Hurts | QB | PHI | 10 | 317 | 13.47 | $13 | $13 | $14 |  |
| 55 | Jameson Williams | WR | DET | 6 | 213 | 10.64 | $13 | $13 | $14 |  |
| 56 | DJ Moore | WR | BUF | 7 | 213 | 12.99 | $13 | $13 | $14 |  |
| 57 | Tyler Warren | TE | IND | 13 | 204 | 12.35 | $13 | $13 | $14 | QUESTIONABLE |
| 58 | Bhayshul Tuten | RB | JAX | 7 | 195 | 13.5 | $13 | $13 | $14 | QUESTIONABLE |
| 59 | Jayden Daniels | QB | WSH | 7 | 314 | 14.94 | $12 | $12 | $13 |  |
| 60 | Rome Odunze | WR | CHI | 10 | 211 | 10.61 | $12 | $12 | $13 | QUESTIONABLE |
| 61 | Carnell Tate | WR | TEN | 9 | 210 | 6.72 | $12 | $11 | $13 | QUESTIONABLE |
| 62 | TreVeyon Henderson | RB | NE | 11 | 192 | 7.51 | $12 | $11 | $13 | QUESTIONABLE |
| 63 | Jadarian Price | RB | SEA | 11 | 186 | 13.26 | $11 | $10 | $12 |  |
| 64 | Harold Fannin Jr. | TE | CLE | 11 | 197 | 5.54 | $10 | $10 | $11 |  |
| 65 | Sam LaPorta | TE | DET | 6 | 196 | 5.82 | $10 | $10 | $11 | QUESTIONABLE |
| 66 | Joe Burrow | QB | CIN | 6 | 302 | 14.44 | $9 | $9 | $10 |  |
| 67 | Christian Watson | WR | GB | 11 | 201 | 5.88 | $9 | $9 | $10 |  |
| 68 | George Kittle | TE | SF | 8 | 192 | 5.46 | $9 | $9 | $10 | QUESTIONABLE |
| 69 | Tucker Kraft | TE | GB | 11 | 191 | 4.5 | $9 | $9 | $10 | QUESTIONABLE |
| 70 | Rico Dowdle | RB | PIT | 9 | 186 | 4.19 | $9 | $9 | $10 |  |
| 71 | Jaylen Warren | RB | PIT | 9 | 185 | 4.96 | $9 | $9 | $10 |  |
| 72 | Jonathon Brooks | RB | CAR | 5 | 184 | 4.11 | $9 | $9 | $10 | QUESTIONABLE |
| 73 | MarShawn Lloyd | RB | GB | 11 | 178 | 4.09 | $9 | $9 | $10 |  |
| 74 | Parker Washington | WR | JAX | 7 | 197 | 6.06 | $8 | $8 | $9 |  |
| 75 | Kyle Pitts Sr. | TE | ATL | 11 | 190 | 6.42 | $8 | $8 | $9 |  |
| 76 | Tony Pollard | RB | TEN | 9 | 181 | 5.37 | $8 | $8 | $9 |  |
| 77 | Mike Evans | WR | SF | 8 | 193 | 6.31 | $7 | $7 | $8 | QUESTIONABLE |
| 78 | DK Metcalf | WR | PIT | 9 | 194 | 5.41 | $6 | $6 | $6 | QUESTIONABLE |
| 79 | Travis Kelce | TE | KC | 5 | 183 | 3.09 | $6 | $6 | $6 |  |
| 80 | Marvin Harrison Jr. | WR | ARI | 14 | 188 | 7.02 | $5 | $5 | $5 |  |
| 81 | Kenny Gainwell | RB | TB | 10 | 178 | 2.97 | $5 | $5 | $5 |  |
| 82 | J.K. Dobbins | RB | DEN | 10 | 170 | 3.23 | $5 | $5 | $5 |  |
| 83 | Josh Jacobs | RB | GB | 11 | 164 | 13.15 | $5 | $5 | $5 | DAY_TO_DAY |
| 84 | Justin Herbert | QB | LAC | 7 | 286 | 7.38 | $4 | $4 | $4 |  |
| 85 | Courtland Sutton | WR | DEN | 10 | 188 | 5.52 | $4 | $4 | $4 |  |
| 86 | Michael Pittman Jr. | WR | PIT | 9 | 187 | 4.32 | $4 | $4 | $4 | QUESTIONABLE |
| 87 | Brock Purdy | QB | SF | 8 | 288 | 4.72 | $3 | $3 | $3 |  |
| 88 | Jaxson Dart | QB | NYG | 8 | 288 | 7.44 | $3 | $3 | $3 |  |
| 89 | Trevor Lawrence | QB | JAX | 7 | 287 | 6.19 | $3 | $3 | $3 |  |
| 90 | Bo Nix | QB | DEN | 10 | 286 | 6.23 | $3 | $3 | $3 |  |
| 91 | Caleb Williams | QB | CHI | 10 | 282 | 7.58 | $3 | $3 | $3 |  |
| 92 | Dak Prescott | QB | DAL | 14 | 281 | 9.04 | $3 | $3 | $3 |  |
| 93 | Matthew Stafford | QB | LAR | 11 | 279 | 6.39 | $3 | $3 | $3 |  |
| 94 | Mark Andrews | TE | BAL | 13 | 172 | 1.53 | $3 | $3 | $3 |  |
| 95 | Chuba Hubbard | RB | CAR | 5 | 166 | 2.66 | $3 | $3 | $3 | QUESTIONABLE |
| 96 | Brandon Aubrey | K | DAL | 14 | 163 | 5.04 | $3 | $3 | $2 |  |
| 97 | Jacory Croskey-Merritt | RB | WSH | 7 | 159 | 1.95 | $3 | $3 | $3 | QUESTIONABLE |
| 98 | RJ Harvey | RB | DEN | 10 | 155 | 1.93 | $3 | $3 | $3 |  |
| 99 | Jordan Mason | RB | MIN | 6 | 155 | 2.26 | $3 | $3 | $3 |  |
| 100 | Blake Corum | RB | LAR | 11 | 154 | 2.79 | $3 | $3 | $3 |  |
| 101 | Texans D/ST | DST | HOU | 8 | 129 | 3.91 | $3 | $3 | $2 | None |
| 102 | Rams D/ST | DST | LAR | 11 | 124 | 4.05 | $3 | $3 | $2 | None |
| 103 | Patrick Mahomes | QB | KC | 5 | 283 | 5.73 | $2 | $2 | $2 | QUESTIONABLE |
| 104 | Kyler Murray | QB | MIN | 6 | 280 | 3.08 | $2 | $2 | $2 |  |
| 105 | Jared Goff | QB | DET | 6 | 267 | 3.0 | $2 | $2 | $2 |  |
| 106 | Michael Wilson | WR | ARI | 14 | 180 | 2.94 | $2 | $2 | $2 |  |
| 107 | Alec Pierce | WR | IND | 13 | 178 | 3.14 | $2 | $2 | $2 |  |
| 108 | Brian Thomas Jr. | WR | JAX | 7 | 177 | 2.82 | $2 | $2 | $2 |  |
| 109 | Wan'Dale Robinson | WR | TEN | 9 | 175 | 2.23 | $2 | $2 | $2 | QUESTIONABLE |
| 110 | Matthew Golden | WR | GB | 11 | 173 | 2.43 | $2 | $2 | $2 |  |
| 111 | Jayden Reed | WR | GB | 11 | 172 | 1.34 | $2 | $2 | $2 |  |
| 112 | Dallas Goedert | TE | PHI | 10 | 171 | 2.27 | $2 | $2 | $2 |  |
| 113 | Jake Ferguson | TE | DAL | 14 | 170 | 1.95 | $2 | $2 | $2 |  |
| 114 | Stefon Diggs | WR | WSH | 7 | 169 | 2.99 | $2 | $2 | $2 |  |
| 115 | Quentin Johnston | WR | LAC | 7 | 167 | 2.0 | $2 | $2 | $2 |  |
| 116 | Dalton Kincaid | TE | BUF | 7 | 166 | 1.55 | $2 | $2 | $2 |  |
| 117 | Chris Godwin Jr. | WR | TB | 10 | 166 | 2.25 | $2 | $2 | $2 |  |
| 118 | Isaiah Likely | TE | NYG | 8 | 165 | 2.03 | $2 | $2 | $2 |  |
| 119 | Josh Downs | WR | IND | 13 | 165 | 1.39 | $2 | $2 | $2 | QUESTIONABLE |
| 120 | Makai Lemon | WR | PHI | 10 | 163 | 1.62 | $2 | $2 | $2 |  |
| 121 | Harrison Mevis | K | LAR | 11 | 157 | 1.32 | $2 | $2 | $2 |  |
| 122 | Aaron Jones Sr. | RB | MIN | 6 | 157 | 2.12 | $2 | $2 | $2 |  |
| 123 | Cameron Dicker | K | LAC | 7 | 157 | 2.23 | $2 | $2 | $2 | QUESTIONABLE |
| 124 | Eddy Pineiro | K | SF | 8 | 156 | 1.09 | $2 | $2 | $2 |  |
| 125 | Jason Myers | K | SEA | 11 | 155 | 1.8 | $2 | $2 | $2 |  |
| 126 | Kyle Monangai | RB | CHI | 10 | 153 | 2.06 | $2 | $2 | $2 | QUESTIONABLE |
| 127 | Ka'imi Fairbairn | K | HOU | 8 | 152 | 1.6 | $2 | $2 | $2 |  |
| 128 | Broncos D/ST | DST | DEN | 10 | 131 | 3.18 | $2 | $2 | $2 | None |
| 129 | Steelers D/ST | DST | PIT | 9 | 123 | 1.6 | $2 | $2 | $2 | None |
| 130 | Seahawks D/ST | DST | SEA | 11 | 122 | 2.53 | $2 | $2 | $2 | None |
| 131 | Ravens D/ST | DST | BAL | 13 | 120 | 1.44 | $2 | $2 | $2 | None |
| 132 | Lions D/ST | DST | DET | 6 | 108 | 0.89 | $2 | $2 | $2 | None |
| 133 | Eagles D/ST | DST | PHI | 10 | 107 | 1.34 | $2 | $2 | $2 | None |
| 134 | Browns D/ST | DST | CLE | 11 | 104 | 0.84 | $2 | $2 | $2 | None |
| 135 | Baker Mayfield | QB | TB | 10 | 266 | 2.29 | $1 | $1 | $1 |  |
| 136 | Jordan Love | QB | GB | 11 | 263 | 1.92 | $1 | $1 | $1 |  |
| 137 | Tyler Shough | QB | NO | 8 | 263 | 1.97 | $1 | $1 | $1 |  |
| 138 | Daniel Jones | QB | IND | 13 | 257 | 1.32 | $1 | $1 | $1 |  |
| 139 | Malik Willis | QB | MIA | 6 | 253 | 0.94 | $1 | $1 | $1 |  |
| 140 | C.J. Stroud | QB | HOU | 8 | 252 | 0.92 | $1 | $1 | $1 |  |
| 141 | Sam Darnold | QB | SEA | 11 | 251 | 1.21 | $1 | $1 | $1 |  |
| 142 | Bryce Young | QB | CAR | 5 | 240 | 0.47 | $1 | $1 | $1 |  |
| 143 | Aaron Rodgers | QB | PIT | 9 | 230 | 0.28 | $1 | $1 | $1 |  |
| 144 | Geno Smith | QB | NYJ | 13 | 228 | 0.21 | $1 | $1 | $1 |  |
| 145 | Cam Ward | QB | TEN | 9 | 223 | 0.45 | $1 | $1 | $1 |  |
| 146 | Jacoby Brissett | QB | ARI | 14 | 222 | 0.27 | $1 | $1 | $1 |  |
| 147 | Fernando Mendoza | QB | LV | 13 | 174 | 0.29 | $1 | $1 | $1 |  |
| 148 | Xavier Worthy | WR | KC | 5 | 171 | 1.58 | $1 | $1 | $1 |  |
| 149 | Jakobi Meyers | WR | JAX | 7 | 169 | 1.6 | $1 | $1 | $1 | QUESTIONABLE |
| 150 | Khalil Shakir | WR | BUF | 7 | 160 | 1.12 | $1 | $1 | $1 | QUESTIONABLE |
| 151 | KC Concepcion | WR | CLE | 11 | 160 | 1.35 | $1 | $1 | $1 |  |
| 152 | De'Zhaun Stribling | WR | SF | 8 | 159 | 2.27 | $1 | $1 | $1 | QUESTIONABLE |
| 153 | Jordan Addison | WR | MIN | 6 | 157 | 2.17 | $1 | $1 | $1 |  |
| 154 | Jalen Coker | WR | CAR | 5 | 156 | 0.84 | $1 | $1 | $1 |  |
| 155 | Romeo Doubs | WR | NE | 11 | 154 | 1.04 | $1 | $1 | $1 |  |
| 156 | Deebo Samuel Sr. | WR | SF | 8 | 153 | 1.15 | $1 | $1 | $1 |  |
| 157 | Jake Bates | K | DET | 6 | 150 | 0.99 | $1 | $1 | $1 |  |
| 158 | Rashid Shaheed | WR | SEA | 11 | 150 | 0.63 | $1 | $1 | $1 |  |
| 159 | Cam Little | K | JAX | 7 | 150 | 1.42 | $1 | $1 | $1 |  |
| 160 | Denzel Boston | WR | CLE | 11 | 150 | 0.32 | $1 | $1 | $1 |  |
| 161 | Harrison Butker | K | KC | 5 | 149 | 1.2 | $1 | $1 | $1 |  |
| 162 | Hunter Henry | TE | NE | 11 | 149 | 0.67 | $1 | $1 | $1 |  |
| 163 | Tyler Loop | K | BAL | 13 | 149 | 0.69 | $1 | $1 | $1 |  |
| 164 | Evan McPherson | K | CIN | 6 | 148 | 0.24 | $1 | $1 | $1 |  |
| 165 | Brenton Strange | TE | JAX | 7 | 148 | 0.28 | $1 | $1 | $1 |  |
| 166 | Juwan Johnson | TE | NO | 8 | 147 | 0.59 | $1 | $1 | $1 |  |
| 167 | Chris Boswell | K | PIT | 9 | 147 | 0.37 | $1 | $1 | $1 |  |
| 168 | Nick Folk | K | ATL | 11 | 146 | 0.04 | $1 | $1 | $1 |  |
| 169 | T.J. Hockenson | TE | MIN | 6 | 146 | 0.72 | $1 | $1 | $1 |  |
| 170 | Cairo Santos | K | CHI | 10 | 146 | 0.4 | $1 | $1 | $1 |  |
| 171 | Kenyon Sadiq | TE | NYJ | 13 | 146 | 0.42 | $1 | $1 | $1 | QUESTIONABLE |
| 172 | Trey Smack | K | GB | 11 | 146 | 0.24 | $1 | $1 | $1 |  |
| 173 | Chase McLaughlin | K | TB | 10 | 145 | 0.14 | $1 | $1 | $1 |  |
| 174 | Tyler Bass | K | BUF | 7 | 145 | 0.07 | $1 | $1 | $1 |  |
| 175 | Kayshon Boutte | WR | HOU | 8 | 145 | 0.14 | $1 | $1 | $1 |  |
| 176 | Will Reichard | K | MIN | 6 | 144 | 0.55 | $1 | $1 | $1 |  |
| 177 | Tre Tucker | WR | LV | 13 | 144 | 0.39 | $1 | $1 | $1 |  |
| 178 | Jake Elliott | K | PHI | 10 | 143 | 0.11 | $1 | $1 | $1 |  |
| 179 | Spencer Shrader | K | IND | 13 | 143 | 0.03 | $1 | $1 | $1 |  |
| 180 | Deshaun Watson | QB | CLE | 11 | 142 | 0.1 | $1 | $1 | $1 |  |
| 181 | Wil Lutz | K | DEN | 10 | 140 | 0.1 | $1 | $1 | $1 |  |
| 182 | Daniel Carlson | K | NO | 8 | 139 | 0.02 | $1 | $1 | $1 |  |
| 183 | Drew Stevens | K | WSH | 7 | 138 | 0.01 | $1 | $1 | $1 |  |
| 184 | Dominic Zvada | K | NYG | 8 | 137 | 0.02 | $1 | $1 | $1 |  |
| 185 | Rachaad White | RB | WSH | 7 | 137 | 1.59 | $1 | $1 | $1 | QUESTIONABLE |
| 186 | Tua Tagovailoa | QB | ATL | 11 | 136 | 0.06 | $1 | $1 | $1 |  |
| 187 | Jauan Jennings | WR | MIN | 6 | 135 | 0.09 | $1 | $1 | $1 |  |
| 188 | Malik Washington | WR | MIA | 6 | 134 | 0.13 | $1 | $1 | $1 |  |
| 189 | Jalen Nailor | WR | LV | 13 | 134 | 0.26 | $1 | $1 | $1 |  |
| 190 | Dalton Schultz | TE | HOU | 8 | 133 | 0.15 | $1 | $1 | $1 |  |
| 191 | Greg Dulcich | TE | MIA | 6 | 131 | 0.04 | $1 | $1 | $1 |  |
| 192 | Ryan Fitzgerald | K | CAR | 5 | 131 | 0.01 | $1 | $1 | $1 |  |
| 193 | Matt Gay | K | LV | 13 | 131 | 0.02 | $1 | $1 | $1 |  |
| 194 | Tyjae Spears | RB | TEN | 9 | 130 | 0.91 | $1 | $1 | $1 |  |
| 195 | Pat Freiermuth | TE | PIT | 9 | 130 | 0.12 | $1 | $1 | $1 |  |
| 196 | Jalen McMillan | WR | TB | 10 | 129 | 0.55 | $1 | $1 | $1 | QUESTIONABLE |
| 197 | Andy Borregales | K | NE | 11 | 129 | 0.03 | $1 | $1 | $1 |  |
| 198 | Andre Szmyt | K | CLE | 11 | 129 | 0.01 | $1 | $1 | $1 |  |
| 199 | Calvin Ridley | WR | TEN | 9 | 128 | 0.28 | $1 | $1 | $1 |  |
| 200 | Joey Slye | K | TEN | 9 | 128 | 0.02 | $1 | $1 | $1 |  |
| 201 | Riley Patterson | K | MIA | 6 | 128 |  | $1 | $1 | $1 |  |
| 202 | Jerry Jeudy | WR | CLE | 11 | 126 | 0.3 | $1 | $1 | $1 |  |
| 203 | Adonai Mitchell | WR | NYJ | 13 | 126 | 0.18 | $1 | $1 | $1 |  |
| 204 | Chad Ryland | K | ARI | 14 | 125 |  | $1 | $1 | $1 |  |
| 205 | Blake Grupe | K | NYJ | 13 | 124 |  | $1 | $1 | $1 |  |
| 206 | Gunnar Helm | TE | TEN | 9 | 124 | 0.05 | $1 | $1 | $1 |  |
| 207 | AJ Barner | TE | SEA | 11 | 124 | 0.08 | $1 | $1 | $1 |  |
| 208 | Devaughn Vele | WR | NO | 8 | 123 | 0.14 | $1 | $1 | $1 |  |
| 209 | Zach Charbonnet | RB | SEA | 11 | 123 | 1.17 | $1 | $1 | $1 | OUT |
| 210 | Terrance Ferguson | TE | LAR | 11 | 123 | 0.34 | $1 | $1 | $1 | QUESTIONABLE |
| 211 | Caleb Douglas | WR | MIA | 6 | 122 | 0.2 | $1 | $1 | $1 |  |
| 212 | Chig Okonkwo | TE | WSH | 7 | 121 | 0.09 | $1 | $1 | $1 |  |
| 213 | Michael Penix Jr. | QB | ATL | 11 | 121 | 0.05 | $1 | $1 | $1 | QUESTIONABLE |
| 214 | Keenan Allen | WR | IND | 13 | 118 | 0.37 | $1 | $1 | $1 |  |
| 215 | Woody Marks | RB | HOU | 8 | 117 | 1.03 | $1 | $1 | $1 |  |
| 216 | Jaylin Noel | WR | HOU | 8 | 113 | 0.1 | $1 | $1 | $1 | QUESTIONABLE |
| 217 | Jordyn Tyson | WR | NO | 8 | 111 | 0.55 | $1 | $1 | $1 | INJURY_RESERVE |
| 218 | Cade Otton | TE | TB | 10 | 109 | 0.02 | $1 | $1 | $1 |  |
| 219 | Justice Hill | RB | BAL | 13 | 108 | 0.24 | $1 | $1 | $1 |  |
| 220 | Brian Robinson Jr. | RB | ATL | 11 | 107 | 1.2 | $1 | $1 | $1 |  |

## Tiers

**QB**
- T1: Josh Allen $24
- T2: Drake Maye $14, Lamar Jackson $14
- T3: Jalen Hurts $13, Jayden Daniels $12, Joe Burrow $9, Justin Herbert $4, Brock Purdy $3
- T4: Jaxson Dart $3, Trevor Lawrence $3, Bo Nix $3, Caleb Williams $3, Dak Prescott $3, Matthew Stafford $3, Patrick Mahomes $2
- T5: Kyler Murray $2, Jared Goff $2, Baker Mayfield $1, Jordan Love $1, Tyler Shough $1, Daniel Jones $1, Malik Willis $1, C.J. Stroud $1, Sam Darnold $1
- T6: Bryce Young $1, Aaron Rodgers $1, Geno Smith $1, Cam Ward $1, Jacoby Brissett $1
- T7: Fernando Mendoza $1
- T8: Deshaun Watson $1, Tua Tagovailoa $1, Michael Penix Jr. $1, Shedeur Sanders $1
- T9: Kirk Cousins $1
- T10: Justin Fields $1, Carson Beck $1, Cade Klubnik $1, Joe Flacco $1, Jameis Winston $1

**RB**
- T1: Jahmyr Gibbs $67, Bijan Robinson $64, Christian McCaffrey $58
- T2: Jonathan Taylor $52, De'Von Achane $47, James Cook III $45, Chase Brown $40, Ashton Jeanty $37
- T3: Kenneth Walker III $37, Saquon Barkley $36, Derrick Henry $35, Omarion Hampton $34, Jeremiyah Love $33, Breece Hall $31, Javonte Williams $29
- T4: Kyren Williams $27, Quinshon Judkins $23, Travis Etienne Jr. $22, Bucky Irving $19, D'Andre Swift $18, Cam Skattebo $17, David Montgomery $15, Rhamondre Stevenson $14, Bhayshul Tuten $13
- T5: TreVeyon Henderson $12, Jadarian Price $11, Rico Dowdle $9, Jaylen Warren $9, Jonathon Brooks $9, MarShawn Lloyd $9, Tony Pollard $8, Kenny Gainwell $5, J.K. Dobbins $5, Josh Jacobs $5, Chuba Hubbard $3, Jacory Croskey-Merritt $3, RJ Harvey $3, Jordan Mason $3, Blake Corum $3, Aaron Jones Sr. $2

**WR**
- T1: Puka Nacua $55, Ja'Marr Chase $53, Jaxon Smith-Njigba $50
- T2: Amon-Ra St. Brown $45
- T3: Justin Jefferson $41, CeeDee Lamb $40, Drake London $35
- T4: A.J. Brown $27
- T5: Nico Collins $25, Rashee Rice $24, Chris Olave $24, Garrett Wilson $23, DeVonta Smith $23, George Pickens $23, Malik Nabers $22
- T6: Zay Flowers $21, Tetairoa McMillan $21, Ladd McConkey $18, Emeka Egbuka $18, Davante Adams $16, Tee Higgins $16, Terry McLaurin $15, Jaylen Waddle $15, Luther Burden III $14
- T7: Jameson Williams $13, DJ Moore $13, Rome Odunze $12, Carnell Tate $12, Christian Watson $9, Parker Washington $8, Mike Evans $7, DK Metcalf $6, Marvin Harrison Jr. $5, Courtland Sutton $4, Michael Pittman Jr. $4, Michael Wilson $2, Alec Pierce $2, Brian Thomas Jr. $2, Wan'Dale Robinson $2, Matthew Golden $2

**TE**
- T1: Trey McBride $27, Brock Bowers $25
- T2: Colston Loveland $16
- T3: Tyler Warren $13, Harold Fannin Jr. $10, Sam LaPorta $10, George Kittle $9, Tucker Kraft $9
- T4: Kyle Pitts Sr. $8, Travis Kelce $6, Mark Andrews $3, Dallas Goedert $2, Jake Ferguson $2, Dalton Kincaid $2, Isaiah Likely $2
- T5: Hunter Henry $1, Brenton Strange $1, Juwan Johnson $1, T.J. Hockenson $1, Kenyon Sadiq $1, Dalton Schultz $1, Greg Dulcich $1, Pat Freiermuth $1, Gunnar Helm $1
- T6: AJ Barner $1, Terrance Ferguson $1, Chig Okonkwo $1, Cade Otton $1, Mike Gesicki $1, Evan Engram $1, Darren Waller $1
- T7: Michael Mayer $1, David Njoku $1, Colby Parkinson $1, Darnell Washington $1, Erick All Jr. $1, Mason Taylor $1, Elijah Arroyo $1, Charlie Kolar $1, Dawson Knox $1
