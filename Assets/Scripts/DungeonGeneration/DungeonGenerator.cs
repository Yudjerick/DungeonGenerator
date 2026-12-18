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
            if (!Validate())
            {
                return;
            }
            for (int i = 0; i < floorGenerators.Count; i++)
            {
                floorGenerators[i].Initialize(this, i, clusterZeroXZ.x, clusterZeroXZ.y);
            }
            foreach (var floorGenerator in floorGenerators)
            {
                floorGenerator.Generate();
            }
        }

        /// <summary>
        /// Checks that the generator is set up correctly and logs what is wrong if it isn't
        /// </summary>
        /// <returns>true if generation can run</returns>
        public bool Validate()
        {
            if (floorGenerators == null || floorGenerators.Count == 0)
            {
                Debug.LogError($"{name}: no floor generators assigned", this);
                return false;
            }
            for (int i = 0; i < floorGenerators.Count; i++)
            {
                if (floorGenerators[i] == null)
                {
                    Debug.LogError($"{name}: floor generator slot {i} is empty. " +
                                   "Assign a FloorGenerator to it or remove the slot", this);
                    return false;
                }
            }
            return true;
        }
    }
}