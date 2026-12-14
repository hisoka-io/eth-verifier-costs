| Case | Calldata B | Forge estimate | Osaka | Glamsterdam | Change | EIP-2780 base | EIP-8037 state gas (state bytes) | Regular execution |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| key owner, exit of a new address, depth 20 | 3,780 | 2,354,361 | 2,406,783 | 3,113,503 | +706,720 | -6,000 | +783,360 (512) | -70,700 |
| key owner, exit of a new address, depth 32 | 4,164 | 2,758,259 | 2,808,645 | 3,515,269 | +706,624 | -6,000 | +783,360 (512) | -70,700 |
| key owner, exit of a new address, scalar with 253 set bits, depth 32 | 4,164 | 3,199,847 | 3,250,113 | 3,956,761 | +706,648 | -6,000 | +783,360 (512) | -70,700 |
| key owner, later note of the address, depth 20 | 1,636 | 981,388 | 1,020,266 | 1,118,694 | +98,428 | -6,000 | +97,920 (64) | +6,484 |
| key owner, later note of the address, depth 32 | 2,020 | 1,384,264 | 1,422,158 | 1,520,586 | +98,428 | -6,000 | +97,920 (64) | +6,484 |
| keystore-account owner, exit of a new address, depth 20 | 3,780 | 2,388,006 | 2,440,339 | 3,147,071 | +706,732 | -6,000 | +783,360 (512) | -70,700 |
| keystore-account owner, exit of a new address, depth 32 | 4,164 | 2,792,000 | 2,842,285 | 3,548,945 | +706,660 | -6,000 | +783,360 (512) | -70,700 |
| group note, payout bound, depth 32 | 2,020 | 2,594,994 | 2,647,326 | 3,265,990 | +618,664 | -6,000 | +685,440 (448) | -60,800 |
