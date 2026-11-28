using System;
using System.Collections.Generic;
using System.Linq;
using SeedsAndCircuits;
using SeedsAndCircuits.Building;
using SeedsAndCircuits.Inventory;
using SeedsAndCircuits.Mods;
using SeedsAndCircuits.Player;
using SeedsAndCircuits.Sky;
using UnityEngine;
using PlayerInventory = SeedsAndCircuits.Inventory.Inventory;

namespace Factions
{
    /// <summary>
    /// Factions and land claims. A Claim Totem claims the land round it for its placer's faction: outsiders can't
    /// build, break, dig, or open its chests and doors there. The totem holds the upkeep: each in-game day it eats a
    /// little of what the claim's blocks are made of. Without it the claim stops protecting after a day, and the totem
    /// crumbles three days later.
    /// <para>
    /// The server keeps everything (saved with the world) and sends the players what the rules need, so their own
    /// machines refuse at once with the same answer.
    /// </para>
    /// </summary>
    public sealed partial class Factions : Mod
    {
        public const string TotemId = "factions.claim_totem";
        const string BookMessage = "book";
        /// <summary>Part of what a claim's blocks cost to make that its upkeep takes each day.</summary>
        const float UpkeepShare = 0.02f;

        static Factions s_Instance;

        FactionBook _book = new FactionBook();
        bool _serving;
        bool _dirty;

        string PermCreate, PermClaim, PermBypass;

        public override void OnLoad()
        {
            s_Instance = this;
            PermCreate = AddPermission("factions.create", "Start a faction", Permissions.Default.Everyone);
            PermClaim = AddPermission("factions.claim", "Place claim totems", Permissions.Default.Everyone);
            PermBypass = AddPermission("factions.bypass", "Ignore claims with /f bypass", Permissions.Default.Admins);

            BuildPermissions.Add(BuildRule);
            WhenTurnedOff(() => BuildPermissions.Remove(BuildRule));
            UseRules.Add(UseRule);
            WhenTurnedOff(() => UseRules.Remove(UseRule));

            Func<int, string> before = Storages.WindowTitle;
            Storages.WindowTitle = id => TotemTitle(id) ?? before?.Invoke(id);
            WhenTurnedOff(() => Storages.WindowTitle = before);

            // Players: the server's book, whenever it changes.
            OnMessage(BookMessage, m =>
            {
                if (IsServer)
                    return;
                try
                {
                    _book = Json.FromJson<FactionBook>(m.Text) ?? new FactionBook();
                }
                catch (Exception e)
                {
                    LogError($"Couldn't read the factions the server sent: {e.Message}");
                }
            });

            LoadModel();
        }

        public override void OnUnload()
        {
            UnloadModel();
            UnhookServer();
            s_Instance = null;
        }

        public override void OnWorldLoaded()
        {
            _book = new FactionBook();
            if (!IsServer)
                return;
            _book = WorldData.Get("book", new FactionBook()) ?? new FactionBook();
            _book.factions ??= new List<Faction>();
            _book.claims ??= new List<Claim>();
            _book.bypassing ??= new List<string>();
            // Totems that went away while the mod was off.
            _book.claims.RemoveAll(c => !PlacedProps.TryGet(c.propId, out PlacedProps.Entry e) || e.ItemId != TotemId);
            HookServer();
            _dirty = true;
        }

        public override void OnWorldUnloaded()
        {
            UnhookServer();
            _book = new FactionBook();
        }

        public override void OnSavingWorld()
        {
            if (_serving)
                WorldData.Set("book", _book);
        }

        public override void OnPlayerJoined(ulong clientId)
        {
            if (_serving)
                SendToClient(clientId, BookMessage, Json.ToJson(_book));
        }

        public override void OnUpdate()
        {
            UpdateLooks();
            if (!_serving)
                return;
            if (_dirty)
            {
                _dirty = false;
                SendToClients(BookMessage, Json.ToJson(_book));
            }
        }

        void Changed() => _dirty = true;

        void HookServer()
        {
            if (_serving)
                return;
            _serving = true;
            PlacedProps.Placed += OnPropPlaced;
            PlacedProps.Removing += OnPropRemoving;
            GameEvents.DayStarted += OnDayStarted;
        }

        void UnhookServer()
        {
            if (!_serving)
                return;
            _serving = false;
            PlacedProps.Placed -= OnPropPlaced;
            PlacedProps.Removing -= OnPropRemoving;
            GameEvents.DayStarted -= OnDayStarted;
        }

        static int Today => SkySystem.Instance != null ? SkySystem.Instance.Day : 0;

        // ------------------------------------------------------------------ rules (every machine)

        string BuildRule(Vector3 position, string playerId) => _book.Refusal(playerId, position.x, position.z);

        string UseRule(int objectId, string playerId)
        {
            if (objectId <= 0 || !PlacedProps.TryGet(objectId, out PlacedProps.Entry entry))
                return null;
            // Chests (the totem is one) and doors only: stations stay usable.
            return IsChestOrDoor(entry.ItemId) ? _book.Refusal(playerId, entry.Position.x, entry.Position.z) : null;
        }

        static readonly Dictionary<string, bool> s_ChestOrDoor = new Dictionary<string, bool>(StringComparer.Ordinal);

        static bool IsChestOrDoor(string itemId)
        {
            if (string.IsNullOrEmpty(itemId))
                return false;
            if (s_ChestOrDoor.TryGetValue(itemId, out bool known))
                return known;
            GameObject prefab = ItemCatalog.Get(itemId)?.PlacePrefab;
            bool yes = prefab != null &&
                       (prefab.GetComponentInChildren<StorageContainer>(true) != null || prefab.GetComponentInChildren<FenceGate>(true) != null);
            s_ChestOrDoor[itemId] = yes;
            return yes;
        }

        // ------------------------------------------------------------------ totems (server)

        void OnPropPlaced(PlacedProps.Entry entry, PlayerInventory placer)
        {
            if (entry.ItemId != TotemId || placer == null)
                return;
            string playerId = placer.PlayerId;
            string refusal = null;
            Faction faction = _book.FactionOf(playerId);
            if (!Permissions.Has(playerId, PermClaim))
                refusal = "You may not claim land here.";
            else if (faction == null && !Permissions.Has(playerId, PermCreate))
                refusal = "Join a faction first.";
            else if (_book.OverlapsOther(faction?.name, entry.Position.x, entry.Position.z) is Claim near)
                refusal = $"Too close to {near.faction}'s land.";
            if (refusal != null)
            {
                // Back into their hands.
                PlacedProps.ServerRemove(entry.Id);
                PlacedProps.GiveTaken(placer, TotemId, entry.Position, toHand: false);
                BuildPermissions.Tell(playerId, refusal);
                return;
            }
            if (faction == null)
            {
                faction = NewFaction(FreeName(NameOf(playerId) ?? "Settlers"), playerId);
                BuildPermissions.Tell(playerId, $"You started {faction.name}. /f to see what you can do.");
            }
            var claim = new Claim
            {
                propId = entry.Id, x = entry.Position.x, y = entry.Position.y, z = entry.Position.z,
                faction = faction.name, paidDay = Today,
            };
            claim.upkeep = UpkeepOf(claim);
            _book.claims.Add(claim);
            Changed();
        }

        void OnPropRemoving(PlacedProps.Entry entry, PlayerInventory taker)
        {
            if (entry.ItemId != TotemId)
                return;
            if (_book.claims.RemoveAll(c => c.propId == entry.Id) > 0)
                Changed();
        }

        void OnDayStarted(int day)
        {
            if (_book.upkeepDay < 0)
                _book.upkeepDay = day - 1;
            // Sleeping skips days: each one is paid for.
            int days = Mathf.Clamp(day - _book.upkeepDay, 1, 30);
            _book.upkeepDay = day;
            foreach (Claim claim in _book.claims.ToList())
            {
                claim.upkeep = UpkeepOf(claim);
                bool paid = true;
                for (int i = 0; i < days && paid; i++)
                    paid = TryPay(claim);
                if (paid)
                {
                    claim.paidDay = day;
                    claim.unpaidSince = -1;
                }
                else if (claim.unpaidSince < 0)
                {
                    claim.unpaidSince = day - Mathf.Max(0, days - 1);
                }
                claim.protects = FactionBook.ShouldProtect(claim, day);
                if (FactionBook.Crumbles(claim, day))
                {
                    Log($"{claim.faction}'s totem crumbled: no upkeep since day {claim.unpaidSince}.");
                    PlacedProps.ServerRemove(claim.propId, shatter: true);
                    _book.claims.Remove(claim);
                }
            }
            Changed();
        }

        /// <summary>What one day of this claim costs, from the blocks round its totem.</summary>
        List<UpkeepItem> UpkeepOf(Claim claim)
        {
            var blocks = new Dictionary<string, int>();
            BlockWorld.CountNear(new Vector3(claim.x, claim.y, claim.z), FactionBook.Radius, blocks);
            return FactionBook.UpkeepFor(blocks, MadeOf, UpkeepShare);
        }

        static readonly Dictionary<string, IReadOnlyDictionary<string, float>> s_MadeOf =
            new Dictionary<string, IReadOnlyDictionary<string, float>>(StringComparer.Ordinal);

        /// <summary>What one of a block costs to make (its recipe's ingredients per block made), or null without a recipe.</summary>
        static IReadOnlyDictionary<string, float> MadeOf(string blockId)
        {
            if (s_MadeOf.TryGetValue(blockId, out IReadOnlyDictionary<string, float> known))
                return known;
            Dictionary<string, float> cost = null;
            foreach (CraftingRecipe r in RecipeCatalog.All)
            {
                if (r.ResultItemId != blockId || !r.IsValid)
                    continue;
                cost = new Dictionary<string, float>(StringComparer.Ordinal);
                float made = Mathf.Max(1, r.ResultCount);
                foreach (ItemStack i in r.Ingredients)
                    if (!i.IsEmpty)
                        cost[i.itemId] = (cost.TryGetValue(i.itemId, out float n) ? n : 0f) + i.count / made;
                break;
            }
            s_MadeOf[blockId] = cost;
            return cost;
        }

        int TotemSlots
        {
            get
            {
                StorageContainer box = ItemCatalog.Get(TotemId)?.PlacePrefab?.GetComponentInChildren<StorageContainer>(true);
                return box != null ? box.SlotCount : 6;
            }
        }

        /// <summary>Takes one day's upkeep out of the totem, all of it or nothing.</summary>
        bool TryPay(Claim claim)
        {
            if (claim.upkeep.Count == 0)
                return true;
            int slots = TotemSlots;
            StorageState state = Storages.Get(claim.propId, slots);
            foreach (UpkeepItem need in claim.upkeep)
            {
                int have = 0;
                foreach (ItemStack s in state.Slots)
                    if (!s.IsEmpty && s.itemId == need.item)
                        have += s.count;
                if (have < need.count)
                    return false;
            }
            foreach (UpkeepItem need in claim.upkeep)
            {
                int left = need.count;
                for (int slot = 0; slot < slots && left > 0; slot++)
                {
                    ItemStack s = Storages.Get(claim.propId, slots).Slots[slot];
                    if (s.IsEmpty || s.itemId != need.item)
                        continue;
                    left -= Storages.TakeDirect(claim.propId, slots, slot, left).count;
                }
            }
            return true;
        }

        /// <summary>The totem's window title: whose land, and what a day costs.</summary>
        string TotemTitle(int id)
        {
            Claim claim = _book.ClaimOf(id);
            if (claim == null)
                return null;
            string cost = claim.upkeep.Count == 0
                ? "no upkeep"
                : string.Join(", ", claim.upkeep.Select(u => $"{u.count} {ItemCatalog.GetName(u.item)}")) + " a day";
            return claim.protects ? $"{claim.faction} · {cost}" : $"{claim.faction} · unprotected · {cost}";
        }

        // ------------------------------------------------------------------ factions (server)

        Faction NewFaction(string name, string leaderId)
        {
            var f = new Faction
            {
                name = name,
                leader = leaderId,
                createdUnix = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                colour = Palette[_book.factions.Count % Palette.Length],
            };
            f.members.Add(new FactionMember { id = leaderId, name = NameOf(leaderId) ?? leaderId });
            _book.factions.Add(f);
            Changed();
            return f;
        }

        static readonly string[] Palette = { "#e0a458", "#7fc8a9", "#8fa7e0", "#d98fb0", "#c8c46a", "#e07a5f", "#9b8fe0", "#6ab8c8" };

        string FreeName(string wanted)
        {
            string name = wanted;
            for (int i = 2; _book.Find(name) != null; i++)
                name = $"{wanted} {i}";
            return name;
        }

        static PlayerSpawn Online(string playerId) =>
            PlayerSpawn.All.FirstOrDefault(p => p != null && p.IsSpawned && p.PlayerId == playerId);

        static string NameOf(string playerId) => Online(playerId)?.DisplayName;
    }
}
