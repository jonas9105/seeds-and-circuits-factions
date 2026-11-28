# Factions

An official, open-source mod for **Seeds & Circuits** servers. Players band together in factions and claim land with
a totem. Outsiders can't build, dig, or open chests and doors on claimed land, as long as the faction keeps the totem
stocked with upkeep.

Status 0.1. Not played on a real server yet. It needs a game version with use rules for mods (after 0.4.1).

## How it works

- **Claim Totem.** Made from 2 logs and 10 stone. Place it and the land within 16 m of it (a circle, all the way up
  and down) belongs to your faction. Placing one without a faction starts a faction named after you.
- **Protection.** On a protected claim, players outside the faction can't build, break, place, dig, or open chests,
  doors and gates. Stations stay usable.
- **Upkeep.** The totem holds items like a small chest. Each in-game day it takes 2% of what the claim's blocks cost
  to make, in the materials they're made of. A bigger base costs more to keep. Days slept through are charged too.
- **Decay.** If the totem can't pay, the claim keeps protecting for one more day. Then it stops protecting, and three
  days later the totem crumbles. Paying again stops the decay.
- **No overlaps.** A totem can't go where its land would overlap another faction's claim.
- **Looks.** The totem's cloth band hides when the claim stops protecting. Its niche fills with goods as more days of
  upkeep go in.

Factions and claims are saved with the world.

## Commands

Type them in chat as `/f ...`. Anyone may use them.

| Command | Does |
| --- | --- |
| `f create <name>` | Starts a faction |
| `f invite <player>` | Invites a player (leader) |
| `f join <faction>` | Joins a faction that invited you |
| `f leave` | Leaves your faction (the last one out takes its land with them) |
| `f kick <player>` | Removes a member (leader) |
| `f leader <player>` | Hands over the lead (leader) |
| `f disband` | Ends the faction, once its totems are taken down (leader) |
| `f rename <name>` | Renames the faction (leader) |
| `f colour <#hex>` | Sets the faction's colour (leader) |
| `f info [faction]` | Members, claims and their upkeep |
| `f list` | Every faction |
| `f here` | Whose land you're standing on |
| `f bypass` | Ignore claims, for admins |

## Permissions

| Permission | Default | Lets a player |
| --- | --- | --- |
| `factions.create` | Everyone | Start a faction |
| `factions.claim` | Everyone | Place claim totems |
| `factions.bypass` | Admins | Ignore claims with `/f bypass` |

With a ranks mod such as the [Admin Kit](https://github.com/jonas9105/seeds-and-circuits-admin-kit), ranks decide who
has them.

## Building

Needs the .NET SDK. Point `GameManaged` at the game's `Seeds & Circuits_Data/Managed` folder, either on the command
line or in a `local.props` (copy `local.props.example`).

```
dotnet build Factions -c Release -p:GameManaged="C:/Games/Seeds & Circuits/Seeds & Circuits_Data/Managed"
```

The mod is built into `Factions/bin/Factions/`. Copy that folder into the game's Mods folder. The mod is "both"
sided. Players joining a server that runs it get it from the server.

`tools/totem.py` makes the totem's model, texture and icons.

## Forks welcome

MIT licensed. Fork it, change it, ship your own. Give your fork its own mod id in `mod.json` so players can tell them
apart.
