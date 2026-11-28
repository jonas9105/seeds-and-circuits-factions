using System;
using System.Collections.Generic;

namespace Factions
{
    /// <summary>A group of players who build together.</summary>
    [Serializable]
    public sealed class Faction
    {
        public string name;
        /// <summary>Hex colour for its name and its claims on the map.</summary>
        public string colour = "#e0a458";
        /// <summary>Player id of the leader (may invite, kick and hand over the lead).</summary>
        public string leader;
        public List<FactionMember> members = new List<FactionMember>();
        /// <summary>Player ids invited and not joined yet.</summary>
        public List<string> invited = new List<string>();
        public long createdUnix;
    }

    [Serializable]
    public sealed class FactionMember
    {
        public string id;
        /// <summary>The name they had when last seen.</summary>
        public string name;
    }

    /// <summary>The land round a claim totem.</summary>
    [Serializable]
    public sealed class Claim
    {
        /// <summary>The totem's placed-object id.</summary>
        public int propId;
        public float x, y, z;
        public string faction;
        /// <summary>The in-game day its upkeep was last paid in full.</summary>
        public int paidDay;
        /// <summary>
        /// The first in-game day it couldn't pay, or -1 while it is paid up. One day after that it stops protecting;
        /// <see cref="FactionBook.CrumbleDays"/> days after that the totem crumbles.
        /// </summary>
        public int unpaidSince = -1;
        /// <summary>It keeps outsiders out (set by the server each day; players are sent it).</summary>
        public bool protects = true;
        /// <summary>What a day's upkeep costs (item id, count; set by the server, for the totem's window and /f info).</summary>
        public List<UpkeepItem> upkeep = new List<UpkeepItem>();
    }

    [Serializable]
    public sealed class UpkeepItem
    {
        public string item;
        public int count;
    }

    /// <summary>Everything Factions saves with a world.</summary>
    [Serializable]
    public sealed class FactionBook
    {
        /// <summary>Metres from the totem a claim reaches (a circle, all the way up and down).</summary>
        public const float Radius = 16f;
        /// <summary>In-game days without upkeep before the claim stops protecting.</summary>
        public const int GraceDays = 1;
        /// <summary>Days after that before the totem crumbles.</summary>
        public const int CrumbleDays = 3;

        public List<Faction> factions = new List<Faction>();
        public List<Claim> claims = new List<Claim>();
        /// <summary>Admins who chose to ignore claims (<c>/f bypass</c>).</summary>
        public List<string> bypassing = new List<string>();
        /// <summary>The last in-game day upkeep was taken for.</summary>
        public int upkeepDay = -1;

        public Faction Find(string name)
        {
            if (string.IsNullOrEmpty(name))
                return null;
            foreach (Faction f in factions)
                if (string.Equals(f.name, name, StringComparison.OrdinalIgnoreCase))
                    return f;
            return null;
        }

        public Faction FactionOf(string playerId)
        {
            if (string.IsNullOrEmpty(playerId))
                return null;
            foreach (Faction f in factions)
                foreach (FactionMember m in f.members)
                    if (m.id == playerId)
                        return f;
            return null;
        }

        public Claim ClaimOf(int propId)
        {
            foreach (Claim c in claims)
                if (c.propId == propId)
                    return c;
            return null;
        }

        /// <summary>The claim whose land this is (x/z within <see cref="Radius"/>), or null.</summary>
        public Claim ClaimAt(float x, float z)
        {
            Claim best = null;
            float bestD = Radius * Radius;
            foreach (Claim c in claims)
            {
                float dx = c.x - x, dz = c.z - z, d = dx * dx + dz * dz;
                if (d <= bestD)
                {
                    best = c;
                    bestD = d;
                }
            }
            return best;
        }

        /// <summary>True while the claim should keep outsiders out (paid, or within its grace day).</summary>
        public static bool ShouldProtect(Claim claim, int today) =>
            claim != null && (claim.unpaidSince < 0 || today - claim.unpaidSince < GraceDays);

        /// <summary>True when the totem should crumble.</summary>
        public static bool Crumbles(Claim claim, int today) =>
            claim != null && claim.unpaidSince >= 0 && today - claim.unpaidSince >= GraceDays + CrumbleDays;

        /// <summary>
        /// Why <paramref name="playerId"/> may not change things at (x, z), or null when they may: land claimed by a
        /// faction they aren't in, while that claim protects.
        /// </summary>
        public string Refusal(string playerId, float x, float z)
        {
            if (string.IsNullOrEmpty(playerId) || bypassing.Contains(playerId))
                return null;
            Claim claim = ClaimAt(x, z);
            if (claim == null || !claim.protects)
                return null;
            Faction owner = Find(claim.faction);
            if (owner == null || owner.members.Exists(m => m.id == playerId))
                return null;
            return $"This land belongs to {owner.name}.";
        }

        /// <summary>A claim of another faction whose land would overlap a new totem's at (x, z), or null.</summary>
        public Claim OverlapsOther(string faction, float x, float z)
        {
            float reach = Radius * 2f;
            foreach (Claim c in claims)
            {
                if (string.Equals(c.faction, faction, StringComparison.OrdinalIgnoreCase))
                    continue;
                float dx = c.x - x, dz = c.z - z;
                if (dx * dx + dz * dz < reach * reach)
                    return c;
            }
            return null;
        }

        /// <summary>
        /// What a claim's upkeep costs for one day: <paramref name="share"/> of what its blocks cost to make, in the
        /// materials they are made of (rounded up per material). <paramref name="blocks"/> = block item id → count;
        /// <paramref name="madeOf"/> gives what one block costs (material item id → amount, may be fractional).
        /// </summary>
        public static List<UpkeepItem> UpkeepFor(IReadOnlyDictionary<string, int> blocks, Func<string, IReadOnlyDictionary<string, float>> madeOf, float share)
        {
            var total = new Dictionary<string, double>(StringComparer.Ordinal);
            if (blocks != null)
            {
                foreach (KeyValuePair<string, int> b in blocks)
                {
                    if (b.Value <= 0 || string.IsNullOrEmpty(b.Key))
                        continue;
                    IReadOnlyDictionary<string, float> cost = madeOf?.Invoke(b.Key);
                    if (cost == null || cost.Count == 0)
                        cost = new Dictionary<string, float> { [b.Key] = 1f };
                    foreach (KeyValuePair<string, float> m in cost)
                    {
                        total.TryGetValue(m.Key, out double n);
                        total[m.Key] = n + m.Value * b.Value * share;
                    }
                }
            }
            var list = new List<UpkeepItem>();
            foreach (KeyValuePair<string, double> t in total)
            {
                int count = (int)Math.Ceiling(t.Value - 1e-6);
                if (count > 0)
                    list.Add(new UpkeepItem { item = t.Key, count = count });
            }
            list.Sort((a, b) => string.CompareOrdinal(a.item, b.item));
            return list;
        }
    }
}
