# 0001. Staff levels: Continuum's power structure for every who-may rule

- **Status:** accepted, 2026-12-22, by the maintainer
- **Pages:** [zone-link](../../spec/zone-link.md#staff-levels-and-scopes) 0.28.0, and
  [lua-server-api](../../spec/lua-server-api.md) next

## Context

ASSS-style servers rank staff `default < mod < smod < sysop`, each group zone-wide or set for one
arena in the staff list. Zone-link grew its own rules beside them: an owner, co-mods, and the
zone-wide `zonelink_arenas` and `zonelink_features`. Every op had its own who-may paragraph, a zone's
mods and smods had no rights over the link at all, and a sysop who owned an arena could end up with
only the owner's group there. A site could not tell who is staff, so it guessed from ownership.

## Decision

Every who-may rule of the link is one named capability, checked in the scope of the arena an op names,
and the levels decide who has which: `arena_settings`, `arena_bots` and `arena_controls` at `mod`;
`arena_upload`, `arena_features`, `arena_privacy`, `arena_comods` and `arena_scripts` at `smod`;
`zonelink_arenas` and `zonelink_features` at `sysop`, zone-wide only. In particular:

1. **An arena's owner is that arena's `smod`**, and a co-mod its `mod`, so an owner may upload scripts.
   The operator's switches (`OwnerWrites`, `OwnerSettings`, `OwnerScripts`, `OwnerControls`,
   `OwnerMay`) still bind owners, and scripts stay off unless the operator turns them on.
2. **A zone-wide `smod` has the owner's content powers on every arena**, owned or not. Approving,
   declining, suspending, transferring and adopting arenas, and players' limits, stay `sysop`.
3. **Zone-wide features and the zone's own Lua modules stay `sysop`.** They put code on the server for
   every arena, so no arena group and no record ever grants them.
4. **The higher level wins.** A player's effective group in an arena is the higher-ranked of their
   zone-wide group and their arena group, so staff never lose their level by owning or co-modding an
   arena.
5. **The site reads rights and never holds them.** It asks the zone (`my_rights`) and offers tools by
   the answer; the zone checks every request afresh. Site administrators get no power in a zone from
   being site administrators. Setting groups from a site, limited to groups below the setter's own,
   may come as a later op.

## Consequences

- A zone whose groups have none of the new capabilities answers every request as before: zone-link
  0.28.0 is a minor version, and every earlier vector still holds.
- A zone that gives the recommended capabilities lets its mods and smods work from a site as they
  already do in the game, and staff the staff list names for one arena may use the owner ops there.
- Servers implement the capability checks and `my_rights`; sites show tools by real rights; the Lua
  API gains level checks so modules stop keeping their own staff lists.
- Zones may still add groups of their own and rank them; this decision builds none in.
