namespace DungeonGeneration
{
    /// <summary>
    /// Search state of one grid cell during a single A* run
    /// </summary>
    public class PathfindingNode
    {
        public int X { get; }
        public int Z { get; }

        /// <summary>Cost of the best known path from the start to this cell</summary>
        public float G { get; set; } = float.PositiveInfinity;
        /// <summary>Estimated cost from this cell to the end</summary>
        public float H { get; }
        public float F => G + H;

        public PathfindingNode Previous { get; set; }

        /// <summary>Best path to this cell is final, the cell is never revisited</summary>
        public bool Closed { get; set; }

        /// <summary>Position in the open set heap, -1 when the node is not in the open set</summary>
        public int HeapIndex { get; set; } = -1;
        public bool InOpenSet => HeapIndex >= 0;

        public PathfindingNode(int x, int z, float h)
        {
            X = x;
            Z = z;
            H = h;
        }
    }
}
