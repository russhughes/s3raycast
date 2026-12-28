# The Sunless Vault — player guide

[Install the game](inside-the-vault.md#install-the-campaign) · [Controls](#controls) · [Combat](#combat) · [Quests](#miras-quests) · [Save and exit](#save-and-exit)

**Escape three cave floors with your Xbox controller.** Each floor has one gatekeeper. Defeat it, pick up the key it drops and find the gate in the southeast. Mira’s quests are optional, but the gold can buy you better gear. The gates only go forward.

![Copper Cells, Glass Catacombs and Ember Court in floor order](images/caverns.png)

## Start playing

On a board, [install the campaign](inside-the-vault.md#install-the-campaign). On a computer, [launch the SDL2 version](inside-the-vault.md#desktop-play) and click the game window. Connect an Xbox controller over USB or pair it through the operating system.

On desktop, losing focus or disconnecting a controller pauses play. Release held keys and controller buttons before pressing **Enter** or **A** to resume. You can use the keyboard while the controller is disconnected.

With a keyboard, move with **WASD**, look with the **arrow keys** and sprint with **Left Shift**. Use **Up/Down** to select replies. **Enter/E** is A, **M/Backspace** is B, **Space** is X, **H** is Y, **Q/F** are LB/RB, **Tab** is View and **Esc** is Menu.

If the game is already running, turn on your controller. When asked, move a stick and release all controls. On the title screen press **A** to continue the latest checkpoint or begin if none exists. Press **X** for a fresh expedition. Starting over leaves your saved run intact until you save again.

![The Sunless Vault title screen with an A button prompt to begin](images/start.png)

### Launch after a power cycle

After a reset, open the board’s MicroPython prompt (`>>>`) over USB. Use the location of `s3pad.py` to choose your launcher.

**Standard installation on any supported board** — `s3pad.py` is in the device root.

```python
from s3raycast_demo import vault
vault.main()
```

**Separate driver for this game** — you installed both `tdplay.py` and `s3pad.py` inside `s3raycast_demo/`.

```python
from s3raycast_demo import tdplay
tdplay.main()
```

If the package is missing, follow the [installation instructions](inside-the-vault.md#install-the-campaign). For first pairing or a controller that was last used elsewhere, see [switching devices](#switching-devices).

## Your first five minutes

1. **Talk to Mira.** You start facing her. Press **A**, select **Accept quest** and press **A** again. Use **B** to leave. Conversations stop the action.
2. **Pick up the nearby tonic.** Turn left toward north and look down with the right stick. Press **A** when the pickup prompt appears. **Y** drinks a tonic, so save it until you need healing.
3. **Explore the Copper Cells.** Tap **B** to check your map. Find the cache marked **C** and open it with **A**. Return to **M** to collect four gold before taking the gate.
4. **Fight the Warden.** Wait for **Guard now!**, block with **LB**, release it and tap **X** for a counter. Pick up the fallen key with **A**. Defeating the Warden alone does not unlock the gate.
5. **Save before leaving.** Press **Menu**, then **Y**. Check for **Checkpoint saved**. Resume with **A**, then go southeast and press **A** at the gate.

### Read the screen

![Starting view showing Mira, the D1 floor indicator, player bars, two tonics, level one, east heading and interaction prompt](images/arrival.png)

Read the top row from left to right. **D1** is your depth. The red bar is health and the green bar is energy. The number beside the yellow **Y** is your tonic count. **L1** is your level, **E** means east and **K** appears when you carry the gate key. The lower strip shows actions, objectives and warnings. In a fight, an incoming attack takes priority.

## Controls

| Control | Action |
|---|---|
| Left stick or D-pad | Walk and strafe |
| Right stick left / right | Turn |
| Right stick up / down | Look up or down. Release to return to level. |
| RT | Sprint |
| A | Talk, pick up, disarm, equip, trade or use the gate |
| X | Tap once per swing. Each swing costs 25 energy, including misses |
| RB | Fire a ranged bolt, costing 35 energy |
| LB | Guard. Each blocked hit costs 15 energy. A late block opens a counterattack |
| Y | Drink a tonic to recover up to six health |
| B | Map. Press B again to return |
| View | Open the quest log. LB or RB switches between quests and equipment. View or B returns to play |
| Menu | Pause. A resumes, Y saves, X loads, Menu opens the exit confirmation |

Face the object and get within 1.35 cells to interact. Looking down makes a nearby potion easier to see. It does not change pickup distance or vertical aim. Older firmware without vertical look keeps the view level.

## Map and navigation

![Partly explored Copper Cells with the gold position marker, Mira and the smith on a wide display](images/map.png)

**B** opens or closes the map. North is always up. The gold square is you. Its small dot points in the direction you face. Dark unexplored areas fill in as you walk. Layouts vary between expeditions.

| Mark | Meaning | Mark | Meaning |
|---|---|---|---|
| M | Mira | S | Smith |
| F | Enemy | ! | Spikes |
| C | Cache | − | Opened cache |
| + | Tonic | K | Dropped key |
| > | Gate | Gold square | You |

Disarm spikes with **A** before stepping on them to earn one gold. Walking over them clears the trap but risks damage. Walls, characters, monsters, caches and gates block movement. Stand close enough for the prompt instead of trying to walk through them.

## Combat

### Learn the counter

The Warden is a good place to practice. Keep enough energy for a block and wait for the cue. A red enemy has started an attack. The red flash alone can be too early for a counter.

**1. Wait for the guard prompt.** Press **LB** in the last 0.35 seconds before a melee hit. Wardens and the Ash King deflect sword strikes and bolts while red.

![The Warden flashes red and the bottom prompt says LB Guard now](images/guard.png)

**2. Release LB and tap X.** A well-timed block opens a 0.75-second window for one free swing with two extra damage. Stay in sword range. On a double attack, only the last hit can open this window.

![The Warden returns to normal and the green prompt offers a free counter with two bonus damage](images/counter.png)

**3. Read the damage.** The gold **4** is the damage dealt. **14 HP** is what the Warden has left. A finishing hit only shows the health the enemy actually lost. Misses and deflections produce no number.

![The counter hits for four and the Warden has fourteen health remaining](images/hit.png)

Enemy bars appear within about three cells. Green turns gold at half health and red at a quarter. Bosses have wider bars. Distant bolt hits can show a number even when the bar is hidden.

### Manage energy

A sword swing costs **25**, a bolt **35** and each blocked hit **15**. You start with 100. A miss costs energy and you cannot guard immediately after an attack. Lower your guard and stop attacking to recover. After a regular attack there is a 0.55-second delay, then you regain 22 energy per second. If you run low, back beyond 1.5 cells to dodge ordinary melee strikes. Watch for ranged attacks.

### Read the enemy

The action strip shows the most urgent threat. **Clear** means you have left the danger area. Stay outside until the attack finishes. Moving back too soon puts you in danger again.

| Enemy | Warning and response |
|---|---|
| Slime | Its splash targets where you stood when it flashed red. Step sideways at least 0.6 cells, or block. |
| Bat | It bites twice, 0.42 seconds apart. Hold LB through both hits with at least 30 energy, or step out of reach. |
| Shade | It casts from up to 3.5 cells away. A sword hit or bolt interrupts the cast. Otherwise move at least 0.75 cells. The curse bypasses guard. |
| Warden | It alternates a slash with a delayed shield bash. Wait for **Guard now!** before pressing LB on the bash, or back away. |
| Ash King | He alternates a melee attack with fire at your previous position. Move at least 1.05 cells to escape the fire. At half health he swings twice and the fire lands sooner. |

![Shade preparing a curse in the Glass Catacombs, with the prompt to move or hit the Shade](images/curse.png)

A bolt can interrupt this Shade from across the room. Aim more precisely than you would with a sword. Bolts reach 4.5 cells and stop at walls.

## Mira's quests

Choose a reply with **Up** or **Down** and confirm with **A**. You can ask for advice, read her answer, then select another reply. **B** or **Goodbye** ends the conversation.

![Mira offers four gold and the reply selector highlights Accept quest](images/offer.png)

Press **View** to check your main goal and Mira’s request. **LB** or **RB** switches between quests and equipment. Completed actions count even if you accept the quest later.

![Quest log showing the main Warden objective and the active Lost Steel request at zero of one](images/journal.png)

| Quest | Objective | Gold |
|---|---|---:|
| Lost Steel | Open the Copper Cells cache and equip the Iron edge. | 4 |
| Quiet Wings | Defeat the Bat and Shade in the Glass Catacombs. | 6 |
| Safe Passage | Clear all three spike traps in the Ember Court. Disarming avoids damage. | 8 |

**Return to Mira and choose Claim before entering the gate.** Each reward is paid once. Leaving without claiming forfeits that floor’s reward. Selling the Iron edge after finding it still counts for Lost Steel.

## Trading and equipment

Face the smith, press **A** and choose **Buy goods** or **Sell items**. Switch lists with **LB** and **RB**. Select an item with **Up** or **Down**. The first **A** shows a quote and the resulting balance. The second **A** completes the trade. **B** cancels the quote.

![Selling an equipped steel sword for four gold raises the balance from twelve to sixteen and lowers attack from four to three](images/sale.png)

In this example, selling the starred sword would leave you with 16 gold and a weaker attack. The best weapon and armor you still own equip automatically. Previously discovered cache gear can be bought back. Gate keys cannot be sold.

| Item | Effect | Buy | Sell |
| --- | --- | ---: | ---: |
| Tonic | Heal up to 6 HP | 4g for two | 1g each |
| Steel sword | +2 attack | 8g | 4g |
| War axe | +4 attack | 22g | 11g |
| Leather vest | +1 defense | 6g | 3g |
| Plate armor | +2 defense | 18g | 9g |

Slime gel, Bat fangs and Shade dust go straight into your bag and sell for 1, 2 and 3 gold each. A fallen tonic still needs to be picked up. **View → RB → X** opens your bag and shows sale prices away from the smith. **B** returns to equipment.

### Going deeper

| Floor | Reward | Gatekeeper |
|---|---|---|
| Copper Cells | Iron edge, +1 damage | Warden |
| Glass Catacombs | Scale mail, −1 incoming damage, minimum one | Warden |
| Ember Court | Sun blade, +3 damage | Ash King, faster below half health |

Every eight XP raises your level, adds two maximum health and restores health. Every second level gained also increases damage. Gold, gear and unused tonics carry between floors.

Using a gate restores up to four health on descent. The final gate ends the expedition once you carry the Ash King’s key.

## Save and exit

- **Save** with **Menu → Y**. Wait for confirmation. The game does not autosave when you descend or quit.
- **Load** with **Menu → X** if a checkpoint exists. Loading discards everything since the save.
- **Resume** with **A** or **B** from pause. The map, journal, shop and dialogue also freeze combat.
- **Exit** with **Menu → Menu** during play. From the title screen, press **Menu** once. The confirmation starts on **Stay**. Choose **Exit game** with **Down** and press **A**. **B** or **Menu** cancels.

![Exit confirmation with Stay highlighted and a warning about unsaved progress](images/exit.png)

After defeat, **A** continues the latest valid save if one exists. **X** starts over. The two checkpoint files protect one expedition, so save before quitting and check the confirmation.

## Switching devices

If the controller connects to the previous device, switch that device off. While the new board shows **Connecting**, **Retrying** or **Connection failed**, use the control for your display.

- **Guition** — tap **Tap to Pair** once on the touchscreen.
- **T-Embed** — hold the wheel down for one second.
- **T-Display-S3** — hold the right button for one second.

When **Pairing** appears, hold Pair on the Xbox controller until its logo flashes quickly. Release the controls once connected. A disconnected run stays paused until you resume it.

A manual request allows up to three scans. If they fail, normal reconnect resumes with the saved pairing. A successful replacement updates the shared s3pad pairing on that board. Only put one controller in pairing mode at a time.

If the controller drops during play, the game pauses. Release all controls when it reconnects and press **A** to resume. If no pairing button is configured, start with `vault.main(force_pair=True)` or `tdplay.main(force_pair=True)` using the launcher you normally use.

## Common questions

| Problem | What to try |
|---|---|
| The gate will not open | Check for **K** in the HUD. Find the fallen key on the map and pick it up. |
| The quest is finished but the gold has not arrived | Go back to Mira and choose **Claim** on that floor. |
| The sword stopped swinging | Tap once per swing, release guard and allow energy to recover. |
| Holding guard still costs health | A bash can break an early guard. Fire and curses require movement or interruption. |
| My floor is smaller than the screenshot | An old 13 × 13 checkpoint retains that layout until the next descent. New expeditions use 23 × 23 caves. |

[See how the game works](inside-the-vault.md) · [Build a first game](tutorial.md)
