using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

namespace Factions
{
    /// <summary>
    /// Reads a Wavefront .obj (what Blender's exporter writes with "Y up"): one mesh per object ("o" or "g" line),
    /// positions, UVs and normals, faces of three or four corners.
    /// </summary>
    static class ObjFile
    {
        public static Dictionary<string, Mesh> Load(string path)
        {
            var meshes = new Dictionary<string, Mesh>();
            if (path == null || !System.IO.File.Exists(path))
                return meshes;

            var positions = new List<Vector3>();
            var uvs = new List<Vector2>();
            var normals = new List<Vector3>();
            var builders = new Dictionary<string, Builder>();
            Builder current = null;

            foreach (string raw in System.IO.File.ReadAllLines(path))
            {
                string[] p = raw.Split(new[] { ' ', '\t' }, System.StringSplitOptions.RemoveEmptyEntries);
                if (p.Length < 2 || p[0].StartsWith("#"))
                    continue;
                switch (p[0])
                {
                    // .obj files are right-handed and Unity is left-handed: mirror x (and turn the faces round, below).
                    case "v": positions.Add(new Vector3(-F(p[1]), F(p[2]), F(p[3]))); break;
                    case "vn": normals.Add(new Vector3(-F(p[1]), F(p[2]), F(p[3]))); break;
                    case "vt": uvs.Add(new Vector2(F(p[1]), F(p[2]))); break;
                    case "o":
                    case "g":
                        if (!builders.TryGetValue(p[1], out current))
                            builders[p[1]] = current = new Builder();
                        break;
                    case "f":
                        if (current == null)
                            builders["Model"] = current = new Builder();
                        int first = current.Positions.Count;
                        for (int i = 1; i < p.Length; i++)
                        {
                            // A corner is position/uv/normal, counted from 1.
                            string[] c = p[i].Split('/');
                            current.Positions.Add(positions[int.Parse(c[0]) - 1]);
                            current.Uvs.Add(c.Length > 1 && c[1].Length > 0 ? uvs[int.Parse(c[1]) - 1] : Vector2.zero);
                            current.Normals.Add(c.Length > 2 && c[2].Length > 0 ? normals[int.Parse(c[2]) - 1] : Vector3.up);
                        }
                        // A fan of triangles, each turned round for the mirrored x.
                        for (int i = 2; i < p.Length - 1; i++)
                        {
                            current.Triangles.Add(first);
                            current.Triangles.Add(first + i);
                            current.Triangles.Add(first + i - 1);
                        }
                        break;
                }
            }

            foreach (KeyValuePair<string, Builder> b in builders)
            {
                if (b.Value.Triangles.Count == 0)
                    continue;
                var mesh = new Mesh { name = b.Key };
                mesh.SetVertices(b.Value.Positions);
                mesh.SetUVs(0, b.Value.Uvs);
                mesh.SetNormals(b.Value.Normals);
                mesh.SetTriangles(b.Value.Triangles, 0);
                mesh.RecalculateBounds();
                meshes[b.Key] = mesh;
            }
            return meshes;
        }

        sealed class Builder
        {
            public readonly List<Vector3> Positions = new List<Vector3>();
            public readonly List<Vector2> Uvs = new List<Vector2>();
            public readonly List<Vector3> Normals = new List<Vector3>();
            public readonly List<int> Triangles = new List<int>();
        }

        // Numbers with a dot whatever the computer's language is set to.
        static float F(string text) => float.Parse(text, CultureInfo.InvariantCulture);
    }
}
