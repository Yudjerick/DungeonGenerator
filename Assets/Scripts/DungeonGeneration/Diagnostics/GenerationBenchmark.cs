using System;
using System.Diagnostics;
using System.Linq;
using UnityEngine;
using Debug = UnityEngine.Debug;
using Random = UnityEngine.Random;

namespace DungeonGeneration.Diagnostics
{
    /// <summary>
    /// Runs dungeon generation on scene start and logs how long it took.
    /// Kept apart from the generator so the generation code carries no measurement logic.
    /// </summary>
    public class GenerationBenchmark : MonoBehaviour
    {
        [SerializeField] private DungeonGenerator generator;

        [Tooltip("Use the seed below so results can be compared between runs")]
        [SerializeField] private bool useFixedSeed = true;
        [SerializeField] private int seed = 12345;

        [Tooltip("Collect garbage before measuring so leftovers from scene loading don't add noise")]
        [SerializeField] private bool collectGarbageBeforeRun = true;

        private void Start()
        {
            if (generator == null)
            {
                Debug.LogError($"[{nameof(GenerationBenchmark)}] Dungeon generator is not assigned", this);
                return;
            }
            if (!generator.Validate())
            {
                Debug.LogError($"[{nameof(GenerationBenchmark)}] Generator setup is invalid, nothing measured", this);
                return;
            }

            int runSeed = useFixedSeed ? seed : Environment.TickCount;
            Random.InitState(runSeed);

            if (collectGarbageBeforeRun)
            {
                GC.Collect();
                GC.WaitForPendingFinalizers();
                GC.Collect();
            }

            var stopwatch = Stopwatch.StartNew();
            generator.Generate();
            stopwatch.Stop();

            int floorCount = generator.floorGenerators.Count;
            int roomCount = generator.floorGenerators.Sum(f => f.Rooms.Count);
            int corridorCells = generator.floorGenerators.Sum(f => f.CorridorCellCount);

            Debug.Log($"[{nameof(GenerationBenchmark)}] Generation time: {stopwatch.Elapsed.TotalMilliseconds:F2} ms " +
                      $"(seed: {runSeed}, floors: {floorCount}, rooms: {roomCount}, corridor cells: {corridorCells})", this);
        }
    }
}
