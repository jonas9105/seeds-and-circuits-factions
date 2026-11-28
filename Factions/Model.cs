using System.Collections.Generic;
using SeedsAndCircuits.Building;
using SeedsAndCircuits.Inventory;
using UnityEngine;

namespace Factions
{
    // The Claim Totem's model (Model/totem.obj + totem.png, made by tools/totem.py). The item starts as a copy of the
    // small chest (items.json), so the placed totem is a container the game already knows how to open, save and sync;
    // here it gets the totem's looks and a 2 x 7 x 2-cell box. On every machine, the cloth band shows while the claim
    // protects, and the niche fills with goods as the upkeep in it lasts longer.
    public sealed partial class Factions
    {
        GameObject _holder;              // inactive: the templates under it never run or show
        GameObject _place, _drop;
        GameObject _chestSource;         // the small chest prefab the place template was copied from
        Material _material;
        bool _materialMatched;
        Dictionary<string, Mesh> _model;
        float _nextLooks;

        void LoadModel()
        {
            _model = ObjFile.Load(GetPath("Model/totem.obj"));
            if (_model.Count == 0)
            {
                LogError("Model/totem.obj is missing or empty.");
                return;
            }
            _holder = new GameObject("Factions (mod prefabs)") { hideFlags = HideFlags.HideAndDontSave };
            _holder.SetActive(false);
            Object.DontDestroyOnLoad(_holder);

            Shader shader = Shader.Find("SeedsAndCircuits/StylizedLit") ?? Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null)
            {
                LogError("No shader to draw the totem with.");
                return;
            }
            _material = new Material(shader) { name = "Claim Totem" };
            SetTexture(LoadTexture("Model/totem.png"));

            _drop = new GameObject("Claim Totem Drop");
            _drop.transform.SetParent(_holder.transform, false);
            AddModel(_drop.transform);

            ItemCatalog.Changed += GiveItemItsModel;
            GiveItemItsModel();
        }

        void UnloadModel()
        {
            ItemCatalog.Changed -= GiveItemItsModel;
            if (_holder != null)
                Object.Destroy(_holder);
            if (_material != null)
                Object.Destroy(_material);
            if (_model != null)
                foreach (Mesh mesh in _model.Values)
                    Object.Destroy(mesh);
            _model = null;
        }

        void AddModel(Transform parent)
        {
            var root = new GameObject("Model");
            root.transform.SetParent(parent, false);
            foreach (KeyValuePair<string, Mesh> piece in _model)
            {
                var go = new GameObject(piece.Key);
                go.transform.SetParent(root.transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = piece.Value;
                go.AddComponent<MeshRenderer>().sharedMaterial = _material;
            }
        }

        /// <summary>
        /// The placed totem: a copy of the small chest's place prefab (its container and the rest the game needs) with
        /// the chest's looks and colliders taken off and the totem's put on.
        /// </summary>
        GameObject BuildPlace(GameObject chest)
        {
            GameObject place = Object.Instantiate(chest, _holder.transform, false);
            place.name = "Claim Totem";
            foreach (Renderer r in place.GetComponentsInChildren<Renderer>(true))
                Object.DestroyImmediate(r);
            foreach (MeshFilter f in place.GetComponentsInChildren<MeshFilter>(true))
                Object.DestroyImmediate(f);
            foreach (Collider c in place.GetComponentsInChildren<Collider>(true))
                Object.DestroyImmediate(c);
            var box = place.AddComponent<BoxCollider>();
            box.size = new Vector3(0.5f, 1.75f, 0.5f);
            box.center = new Vector3(0f, 0.875f, 0f);
            AddModel(place.transform);
            return place;
        }

        void GiveItemItsModel()
        {
            ItemDefinition item = ItemCatalog.Get(TotemId);
            if (item == null || _holder == null)
                return;
            // The copy's place prefab is the small chest's until the world's items are in.
            GameObject chest = ItemCatalog.Get("chest_small")?.PlacePrefab;
            if (chest != null && chest != _chestSource)
            {
                if (_place != null)
                    Object.Destroy(_place);
                _chestSource = chest;
                _place = BuildPlace(chest);
            }
            if (_place != null)
                item.PlacePrefab = _place;
            item.DropPrefab = _drop;
            item.HeldPrefab = null;
            s_ChestOrDoor.Clear();

            // The game's props' material settings (pixel texture and the rest), with the totem's picture.
            if (_materialMatched)
                return;
            MeshRenderer game = chest != null ? chest.GetComponentInChildren<MeshRenderer>(true) : null;
            if (game != null && game.sharedMaterial != null)
            {
                _materialMatched = true;
                _material.shader = game.sharedMaterial.shader;
                _material.CopyPropertiesFromMaterial(game.sharedMaterial);
                SetTexture(LoadTexture("Model/totem.png"));
            }
        }

        void SetTexture(Texture picture)
        {
            if (picture == null)
                return;
            foreach (string property in new[] { "_BaseMap", "_MainTex" })
                if (_material.HasProperty(property))
                    _material.SetTexture(property, picture);
        }

        /// <summary>Every machine, now and then: each placed totem's cloth and niche.</summary>
        void UpdateLooks()
        {
            if (Time.unscaledTime < _nextLooks)
                return;
            _nextLooks = Time.unscaledTime + 1f;
            int slots = TotemSlots;
            foreach (Claim claim in _book.claims)
            {
                PlacedProp prop = PlacedProps.InstanceOf(claim.propId);
                Transform model = prop != null ? prop.transform.Find("Model") : null;
                if (model == null)
                    continue;
                SetShown(model, "Cloth", claim.protects);
                float days = DaysStocked(claim, slots);
                SetShown(model, "Upkeep_1", days >= 1f);
                SetShown(model, "Upkeep_2", days >= 3f);
                SetShown(model, "Upkeep_3", days >= 7f);
            }
        }

        /// <summary>How many days the goods in the totem would pay for (a week when it costs nothing).</summary>
        static float DaysStocked(Claim claim, int slots)
        {
            if (claim.upkeep.Count == 0)
                return 7f;
            StorageState state = Storages.Get(claim.propId, slots);
            float days = float.MaxValue;
            foreach (UpkeepItem need in claim.upkeep)
            {
                int have = 0;
                foreach (ItemStack s in state.Slots)
                    if (!s.IsEmpty && s.itemId == need.item)
                        have += s.count;
                days = Mathf.Min(days, have / (float)need.count);
            }
            return days;
        }

        static void SetShown(Transform model, string part, bool shown)
        {
            Transform t = model.Find(part);
            if (t != null && t.gameObject.activeSelf != shown)
                t.gameObject.SetActive(shown);
        }
    }
}
