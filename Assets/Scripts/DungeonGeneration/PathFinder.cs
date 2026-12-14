using System;
using System.Collections.Generic;
using UnityEngine;

namespace DungeonGeneration
{
    /// <summary>
    /// A* search on the floor grid with 4-directional movement.
    /// Used to route corridors between room doors.
    /// </summary>
    public class Pathfinder
    {
        private const float StepCost = 1f;

        private static readonly int[] NeighbourOffsetX = { 1, -1, 0, 0 };
        private static readonly int[] NeighbourOffsetZ = { 0, 0, 1, -1 };

        private readonly bool[,] _solidMap;
        private readonly int _width;
        private readonly int _depth;
        private readonly PathfindingNode[,] _nodes;

        private readonly int _startX;
        private readonly int _startZ;
        private readonly int _endX;
        private readonly int _endZ;
        private readonly float _turnPenalty;

        /// <param name="solidMap">Cells occupied by rooms; corridors can't pass through them</param>
        /// <param name="turnPenalty">
        /// Extra cost for changing direction. Makes corridors straight instead of zigzagging.
        /// With 0 any shortest path may be returned.
        /// </param>
        public Pathfinder(bool[,] solidMap, int startX, int startZ, int endX, int endZ, float turnPenalty = 0f)
        {
            _solidMap = solidMap;
            _width = solidMap.GetLength(0);
            _depth = solidMap.GetLength(1);
            _nodes = new PathfindingNode[_width, _depth];
            _startX = startX;
            _startZ = startZ;
            _endX = endX;
            _endZ = endZ;
            _turnPenalty = Mathf.Max(0f, turnPenalty);
        }

        /// <summary>
        /// Manhattan distance: admissible for 4-directional movement with unit step cost
        /// </summary>
        public static int Heuristic(int fromX, int fromZ, int toX, int toZ)
        {
            return Math.Abs(fromX - toX) + Math.Abs(fromZ - toZ);
        }

        /// <summary>
        /// Finds a path between start and end cells. The start and end cells themselves may be solid
        /// (doors lie on room borders), all intermediate cells must be free.
        /// </summary>
        /// <returns>Grid cells (x, 0, z) ordered from end to start, or null if there is no path</returns>
        public List<Vector3> FindPath()
        {
            if (!IsInBounds(_startX, _startZ) || !IsInBounds(_endX, _endZ))
            {
                Debug.LogWarning($"Pathfinder: start ({_startX}, {_startZ}) or end ({_endX}, {_endZ}) is outside the {_width}x{_depth} grid");
                return null;
            }

            var openSet = new PathfindingOpenSet();
            PathfindingNode start = GetNode(_startX, _startZ);
            start.G = 0;
            openSet.Add(start);

            while (openSet.Count > 0)
            {
                PathfindingNode current = openSet.PopMin();
                if (current.X == _endX && current.Z == _endZ)
                {
                    return BuildPath(current);
                }
                current.Closed = true;

                for (int i = 0; i < NeighbourOffsetX.Length; i++)
                {
                    int x = current.X + NeighbourOffsetX[i];
                    int z = current.Z + NeighbourOffsetZ[i];
                    if (!IsPassable(x, z))
                    {
                        continue;
                    }

                    PathfindingNode neighbour = GetNode(x, z);
                    if (neighbour.Closed)
                    {
                        continue;
                    }

                    float g = current.G + StepCost + TurnCost(current, x, z);
                    if (g >= neighbour.G)
                    {
                        continue;
                    }

                    neighbour.G = g;
                    neighbour.Previous = current;
                    if (neighbour.InOpenSet)
                    {
                        openSet.OnCostDecreased(neighbour);
                    }
                    else
                    {
                        openSet.Add(neighbour);
                    }
                }
            }

            Debug.Log($"Pathfinder: no path from ({_startX}, {_startZ}) to ({_endX}, {_endZ})");
            return null;
        }

        private float TurnCost(PathfindingNode current, int nextX, int nextZ)
        {
            if (_turnPenalty <= 0f || current.Previous == null)
            {
                return 0f;
            }
            bool sameDirection = current.X - current.Previous.X == nextX - current.X
                && current.Z - current.Previous.Z == nextZ - current.Z;
            return sameDirection ? 0f : _turnPenalty;
        }

        private bool IsInBounds(int x, int z)
        {
            return x >= 0 && x < _width && z >= 0 && z < _depth;
        }

        private bool IsPassable(int x, int z)
        {
            if (!IsInBounds(x, z))
            {
                return false;
            }
            return !_solidMap[x, z] || (x == _endX && z == _endZ);
        }

        private PathfindingNode GetNode(int x, int z)
        {
            PathfindingNode node = _nodes[x, z];
            if (node == null)
            {
                node = new PathfindingNode(x, z, Heuristic(x, z, _endX, _endZ));
                _nodes[x, z] = node;
            }
            return node;
        }

        private static List<Vector3> BuildPath(PathfindingNode end)
        {
            var path = new List<Vector3>();
            for (PathfindingNode node = end; node != null; node = node.Previous)
            {
                path.Add(new Vector3(node.X, 0, node.Z));
            }
            return path;
        }
    }
}
