using Mirror;
using UnityEngine;
using UnityEngine.AI;

/// <summary>
/// Moves the enemy towards a player. Movement is simulated on the server only:
/// clients receive the position through NetworkTransform, so the NavMeshAgent
/// must never run there, otherwise it would fight the synced position.
/// </summary>
[RequireComponent(typeof(NavMeshAgent))]
public class EnemyMoveComponent : NetworkBehaviour
{
    private GameObject _player;
    private NavMeshAgent _agent;

    private void Awake()
    {
        _agent = GetComponent<NavMeshAgent>();
        // The agent is also disabled in the prefab, so it doesn't try to attach
        // to a NavMesh on clients before this runs
        _agent.enabled = false;
    }

    public override void OnStartServer()
    {
        // NavMesh is baked on the server before enemies are spawned
        _agent.enabled = true;
    }

    private void Start()
    {
        if (isServer)
        {
            _player = GameObject.FindGameObjectWithTag("Player");
        }
    }

    [ServerCallback]
    private void Update()
    {
        MoveToPlayer();
    }

    private void MoveToPlayer()
    {
        if (_player != null && _agent.isActiveAndEnabled && _agent.isOnNavMesh)
        {
            _agent.SetDestination(_player.transform.position);
        }
    }
}
