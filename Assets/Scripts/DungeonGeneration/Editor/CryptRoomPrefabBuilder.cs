using System.IO;
using UnityEditor;
using UnityEngine;

namespace DungeonGeneration.EditorTools
{
    /// <summary>
    /// Builds the crypt room prefab (3x3 cells, groin-vaulted hall with four columns, three doors)
    /// from crypt_3x3.fbx. Runs once automatically when the prefab is missing; rebuild with
    /// Tools/Dungeon/Build Crypt Room Prefab.
    /// </summary>
    public class CryptRoomPrefabBuilder : AssetPostprocessor
    {
        private const string ModelPath = "Assets/Graphics/3D/Fortress/Rooms/Crypt/crypt_3x3.fbx";
        private const string PrefabPath = "Assets/Prefabs/Rooms/Fortress/Crypt/Room_Crypt_1x3x3.prefab";

        private static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            if (File.Exists(PrefabPath) || AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath) == null)
            {
                return;
            }
            EditorApplication.delayCall += () =>
            {
                if (!File.Exists(PrefabPath))
                {
                    Build();
                }
            };
        }

        [MenuItem("Tools/Dungeon/Build Crypt Room Prefab")]
        public static void Build()
        {
            var room = RoomPrefabBuildUtility.CreateRoom("Room_Crypt_1x3x3", 3, 3, out var root);
            try
            {
                var model = RoomPrefabBuildUtility.AddModel(ModelPath, root.transform);
                RoomPrefabBuildUtility.AddDoor(room, "Door_South", new Vector3(3, 0, -3), 0);
                RoomPrefabBuildUtility.AddDoor(room, "Door_East", new Vector3(9, 0, 3), -90);
                RoomPrefabBuildUtility.AddDoor(room, "Door_North", new Vector3(0, 0, 9), 180);

                // central vault crown is at 2.35
                RoomPrefabBuildUtility.AddPrefab(RoomPrefabBuildUtility.LanternPath, root.transform, "LanternCeiling",
                    new Vector3(3, 2.35f - RoomPrefabBuildUtility.LanternHeight, 3), 0);
                // interior walls are 1.25 from the cell centre line; the torch back plate is 0.1 behind its pivot
                RoomPrefabBuildUtility.AddPrefab(RoomPrefabBuildUtility.TorchPath, root.transform, "TorchWall_West", new Vector3(-1.15f, 0.24f, 3), 0);
                RoomPrefabBuildUtility.AddPrefab(RoomPrefabBuildUtility.TorchPath, root.transform, "TorchWall_North", new Vector3(6, 0.24f, 7.15f), 90);

                RoomPrefabBuildUtility.Save(root, PrefabPath, model);
            }
            finally
            {
                Object.DestroyImmediate(root);
            }
        }
    }
}
