using System;
using System.Collections.Generic;
using System.Linq;
using SeedsAndCircuits;
using SeedsAndCircuits.DebugConsole;
using SeedsAndCircuits.Inventory;
using SeedsAndCircuits.Player;
using UnityEngine;

namespace Factions
{
    // /f in chat: anyone may use it (Everyone). Runs on the server, as the player who typed it.
    public sealed partial class Factions
    {
        static readonly string[] Subcommands =
            { "create", "invite", "join", "leave", "kick", "leader", "disband", "rename", "colour", "info", "list", "here", "bypass" };

        const string Usage =
            "create <name> | invite <player> | join <faction> | leave | kick <player> | leader <player> | disband | " +
            "rename <name> | colour <#hex> | info [faction] | list | here | bypass";

        [ConsoleCommandAttribute("f", "Factions and land claims.", Usage = Usage, Completions = nameof(CompleteF), Everyone = true)]
        static void FCommand(ConsoleArgs args)
        {
            Factions kit = s_Instance;
            if (kit == null || !kit._serving)
            {
                args.Error("Factions are kept by the server.");
                return;
            }
            PlayerSpawn me = Caller();
            if (me == null || string.IsNullOrEmpty(me.PlayerId))
            {
                args.Error("Only players have factions.");
                return;
            }
            kit.Run(args, me, args.String(0, "info").ToLowerInvariant());
        }

        static PlayerSpawn Caller()
        {
            Transform t = DebugConsole.FindPlayer();
            return t != null ? t.GetComponentInParent<PlayerSpawn>() : null;
        }

        void Run(ConsoleArgs args, PlayerSpawn me, string sub)
        {
            string myId = me.PlayerId;
            Faction mine = _book.FactionOf(myId);
            bool leader = mine != null && mine.leader == myId;
            switch (sub)
            {
                case "create":
                {
                    string name = args.Rest(1)?.Trim();
                    if (mine != null) { args.Error($"You are in {mine.name}. Leave it first."); return; }
                    if (!Permissions.Has(myId, PermCreate)) { args.Error("You may not start a faction."); return; }
                    if (!ValidName(args, name)) return;
                    Faction f = NewFaction(name, myId);
                    args.Print($"You started {f.name}.");
                    return;
                }
                case "invite":
                {
                    if (!NeedLeader(args, mine, leader)) return;
                    PlayerSpawn who = OnlineNamed(args, args.Rest(1));
                    if (who == null) return;
                    if (_book.FactionOf(who.PlayerId) == mine) { args.Error($"{who.DisplayName} is in {mine.name} already."); return; }
                    if (!mine.invited.Contains(who.PlayerId))
                        mine.invited.Add(who.PlayerId);
                    Changed();
                    GameChatSay(who, $"{me.DisplayName} invites you to {mine.name}. /f join {mine.name}");
                    args.Print($"Invited {who.DisplayName}.");
                    return;
                }
                case "join":
                {
                    Faction f = _book.Find(args.Rest(1)?.Trim());
                    if (f == null) { args.Error("No faction is called that. /f list"); return; }
                    if (mine == f) { args.Error($"You are in {f.name} already."); return; }
                    if (!f.invited.Contains(myId)) { args.Error($"{f.name} hasn't invited you."); return; }
                    if (mine != null) Leave(mine, myId);
                    f.invited.Remove(myId);
                    f.members.Add(new FactionMember { id = myId, name = me.DisplayName });
                    Changed();
                    args.Print($"You joined {f.name}.");
                    return;
                }
                case "leave":
                {
                    if (mine == null) { args.Error("You aren't in a faction."); return; }
                    string name = mine.name;
                    Leave(mine, myId);
                    Changed();
                    args.Print($"You left {name}.");
                    return;
                }
                case "kick":
                {
                    if (!NeedLeader(args, mine, leader)) return;
                    string text = args.Rest(1)?.Trim();
                    FactionMember m = mine.members.FirstOrDefault(x => string.Equals(x.name, text, StringComparison.OrdinalIgnoreCase) || x.id == text);
                    if (m == null) { args.Error($"Nobody in {mine.name} is called {text}."); return; }
                    if (m.id == myId) { args.Error("That's you. /f leave"); return; }
                    mine.members.Remove(m);
                    Changed();
                    args.Print($"{m.name} is out of {mine.name}.");
                    return;
                }
                case "leader":
                {
                    if (!NeedLeader(args, mine, leader)) return;
                    string text = args.Rest(1)?.Trim();
                    FactionMember m = mine.members.FirstOrDefault(x => string.Equals(x.name, text, StringComparison.OrdinalIgnoreCase));
                    if (m == null) { args.Error($"Nobody in {mine.name} is called {text}."); return; }
                    mine.leader = m.id;
                    Changed();
                    args.Print($"{m.name} leads {mine.name} now.");
                    return;
                }
                case "disband":
                {
                    if (!NeedLeader(args, mine, leader)) return;
                    if (_book.claims.Any(c => c.faction == mine.name)) { args.Error("Take down its claim totems first."); return; }
                    _book.factions.Remove(mine);
                    Changed();
                    args.Print($"{mine.name} is no more.");
                    return;
                }
                case "rename":
                {
                    if (!NeedLeader(args, mine, leader)) return;
                    string name = args.Rest(1)?.Trim();
                    if (!ValidName(args, name)) return;
                    foreach (Claim c in _book.claims.Where(c => c.faction == mine.name))
                        c.faction = name;
                    mine.name = name;
                    Changed();
                    args.Print($"Your faction is {name} now.");
                    return;
                }
                case "colour":
                case "color":
                {
                    if (!NeedLeader(args, mine, leader)) return;
                    string hex = args.String(1);
                    if (hex != null && !hex.StartsWith("#")) hex = "#" + hex;
                    if (hex == null || !ColorUtility.TryParseHtmlString(hex, out _)) { args.Error("Give a colour like #e0a458."); return; }
                    mine.colour = hex;
                    Changed();
                    args.Print($"<color={hex}>{mine.name}</color>");
                    return;
                }
                case "info":
                {
                    Faction f = args.Has(1) ? _book.Find(args.Rest(1).Trim()) : mine;
                    if (f == null) { args.Print(args.Has(1) ? "No faction is called that. /f list" : $"You aren't in a faction. /f create <name>, or ask to be invited.\n/f {Usage}"); return; }
                    string leaderName = f.members.FirstOrDefault(m => m.id == f.leader)?.name ?? "nobody";
                    args.Print($"<color={f.colour}>{f.name}</color>, led by {leaderName}");
                    args.Print(string.Join(", ", f.members.Select(m => m.name)));
                    foreach (Claim c in _book.claims.Where(c => c.faction == f.name))
                        args.Print($"Claim at {Mathf.RoundToInt(c.x)}, {Mathf.RoundToInt(c.z)}" + (c.protects ? "" : ", unprotected") + $", {UpkeepText(c)}");
                    return;
                }
                case "list":
                    if (_book.factions.Count == 0) { args.Print("No factions yet."); return; }
                    foreach (Faction f in _book.factions.OrderByDescending(f => f.members.Count))
                        args.Print($"<color={f.colour}>{f.name}</color>  {f.members.Count} members, {_book.claims.Count(c => c.faction == f.name)} claims");
                    return;
                case "here":
                {
                    Vector3 at = me.transform.position;
                    Claim c = _book.ClaimAt(at.x, at.z);
                    if (c == null) { args.Print("Nobody claims this land."); return; }
                    args.Print($"{c.faction}'s land" + (c.protects ? "" : " (unprotected)") + $", {UpkeepText(c)}");
                    return;
                }
                case "bypass":
                {
                    if (!Permissions.Has(myId, PermBypass)) { args.Error("You may not ignore claims."); return; }
                    bool on = !_book.bypassing.Contains(myId);
                    if (on) _book.bypassing.Add(myId); else _book.bypassing.Remove(myId);
                    Changed();
                    args.Print(on ? "You ignore claims now." : "Claims apply to you again.");
                    return;
                }
                default:
                    args.Error($"/f {Usage}");
                    return;
            }
        }

        void Leave(Faction f, string playerId)
        {
            f.members.RemoveAll(m => m.id == playerId);
            if (f.members.Count == 0)
            {
                // Nobody left: its land goes with it.
                foreach (Claim c in _book.claims.Where(c => c.faction == f.name).ToList())
                    c.protects = false;
                _book.claims.RemoveAll(c => c.faction == f.name);
                _book.factions.Remove(f);
            }
            else if (f.leader == playerId)
            {
                f.leader = f.members[0].id;
            }
        }

        static string UpkeepText(Claim c) =>
            c.upkeep.Count == 0 ? "no upkeep" : string.Join(", ", c.upkeep.Select(u => $"{u.count} {ItemCatalog.GetName(u.item)}")) + " a day";

        static bool NeedLeader(ConsoleArgs args, Faction mine, bool leader)
        {
            if (mine == null) { args.Error("You aren't in a faction."); return false; }
            if (!leader) { args.Error($"Only {mine.name}'s leader can do that."); return false; }
            return true;
        }

        bool ValidName(ConsoleArgs args, string name)
        {
            if (string.IsNullOrWhiteSpace(name) || name.Length > 24 || name.Any(ch => !(char.IsLetterOrDigit(ch) || ch == ' ' || ch == '\'' || ch == '-')))
            {
                args.Error("Name it with up to 24 letters, digits and spaces.");
                return false;
            }
            if (_book.Find(name) != null)
            {
                args.Error($"There is a {name} already.");
                return false;
            }
            return true;
        }

        static PlayerSpawn OnlineNamed(ConsoleArgs args, string text)
        {
            text = text?.Trim();
            PlayerSpawn p = PlayerSpawn.All.FirstOrDefault(x => x != null && x.IsSpawned && string.Equals(x.DisplayName, text, StringComparison.OrdinalIgnoreCase));
            if (p == null)
                args.Error(string.IsNullOrEmpty(text) ? "Who?" : $"Nobody here is called {text}.");
            return p;
        }

        /// <summary>A line in one player's chat, from the server.</summary>
        static void GameChatSay(PlayerSpawn to, string text) => SeedsAndCircuits.Chat.GameChat.SendTo(to.OwnerClientId, text);

        static IEnumerable<string> CompleteF(ConsoleCompletion c)
        {
            FactionBook book = s_Instance?._book;
            if (c.ArgIndex == 0)
                return Subcommands;
            string sub = c.PreviousWords.Count > 0 ? c.PreviousWords[0].ToLowerInvariant() : "";
            switch (sub)
            {
                case "invite": return c.ArgIndex == 1 ? DebugConsole.PlayerNames() : null;
                case "join": case "info": return c.ArgIndex == 1 ? book?.factions.Select(f => f.name) : null;
                case "kick": case "leader": return c.ArgIndex == 1 ? book?.factions.SelectMany(f => f.members).Select(m => m.name) : null;
                default: return null;
            }
        }
    }
}
