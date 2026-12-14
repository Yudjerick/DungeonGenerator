using System.Collections.Generic;

namespace DungeonGeneration
{
    /// <summary>
    /// Binary min-heap of A* nodes ordered by F, ties broken by smaller H
    /// (nodes closer to the end go first, so fewer cells are expanded).
    /// Keeps each node's HeapIndex up to date so cost decreases can be applied in place.
    /// </summary>
    public class PathfindingOpenSet
    {
        private readonly List<PathfindingNode> _heap = new List<PathfindingNode>();

        public int Count => _heap.Count;

        public void Add(PathfindingNode node)
        {
            node.HeapIndex = _heap.Count;
            _heap.Add(node);
            SiftUp(node.HeapIndex);
        }

        public PathfindingNode PopMin()
        {
            PathfindingNode min = _heap[0];
            int lastIndex = _heap.Count - 1;
            Move(_heap[lastIndex], 0);
            _heap.RemoveAt(lastIndex);
            if (_heap.Count > 0)
            {
                SiftDown(0);
            }
            min.HeapIndex = -1;
            return min;
        }

        /// <summary>Restores heap order after the node's G was lowered</summary>
        public void OnCostDecreased(PathfindingNode node)
        {
            SiftUp(node.HeapIndex);
        }

        private static bool Less(PathfindingNode a, PathfindingNode b)
        {
            if (a.F != b.F)
            {
                return a.F < b.F;
            }
            return a.H < b.H;
        }

        private void SiftUp(int index)
        {
            PathfindingNode node = _heap[index];
            while (index > 0)
            {
                int parent = (index - 1) / 2;
                if (!Less(node, _heap[parent]))
                {
                    break;
                }
                Move(_heap[parent], index);
                index = parent;
            }
            Move(node, index);
        }

        private void SiftDown(int index)
        {
            PathfindingNode node = _heap[index];
            int count = _heap.Count;
            while (true)
            {
                int child = index * 2 + 1;
                if (child >= count)
                {
                    break;
                }
                if (child + 1 < count && Less(_heap[child + 1], _heap[child]))
                {
                    child++;
                }
                if (!Less(_heap[child], node))
                {
                    break;
                }
                Move(_heap[child], index);
                index = child;
            }
            Move(node, index);
        }

        private void Move(PathfindingNode node, int index)
        {
            _heap[index] = node;
            node.HeapIndex = index;
        }
    }
}
