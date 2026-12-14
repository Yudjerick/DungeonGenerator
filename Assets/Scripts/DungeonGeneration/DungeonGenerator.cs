using NaughtyAttributes;
using System.Collections.Generic;
using Unity.Mathematics;
using UnityEngine;

namespace DungeonGeneration
{
    public class DungeonGenerator : MonoBehaviour
    {
        
        [field: SerializeField] public List<FloorGenerator> floorGenerators { get; set; } = new List<FloorGenerator>();

        [SerializeField] private int2 clusterZeroXZ;

        [Button]
        public void Generate()
        {
            foreach (var floorGenerator in floorGenerators)
            {
                floorGenerator.Initialize(this, floorGenerators.IndexOf(floorGenerator), clusterZeroXZ.x, clusterZeroXZ.y);
            }
            foreach (var floorGenerator in floorGenerators)
            {
                floorGenerator.Generate();
            }
        }
    }
}