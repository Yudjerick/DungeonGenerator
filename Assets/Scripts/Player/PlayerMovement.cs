using DungeonGeneration;
using Mirror;
using NaughtyAttributes;
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

public class PlayerMovement : MonoBehaviour
{
    private Rigidbody rb;
    [SerializeField] private float walkingSpeed = 7.5f;
    [SerializeField] private float sprintSpeed;
    [SerializeField] private float crouchSpeed;
    private float _moveSpeed;

    [SerializeField] private float jumpSpeed;
    [SerializeField] private float jumpRequestMaxTime = 0.2f;
    [SerializeField] private float maxSlopeAngle = 50f;
    [Tooltip("How far below the feet the floor may be for a walking player to stick to it instead of taking off")]
    [SerializeField] private float groundSnapDistance = 0.15f;
    [SerializeField] private float maxSnapSpeed = 5f;
    private const float GroundProbeLift = 0.1f;
    private const float GroundTouchDistance = 0.04f;
    private const float GroundGapTolerance = 0.015f;
    private const float MinSupportNormalY = 0.3f;
    private const float JumpGroundIgnoreTime = 0.1f;
    private readonly RaycastHit[] _groundHits = new RaycastHit[16];
    private bool _isGrounded;
    private float _groundIgnoreTimer;
    private bool _canJump;
    private bool _jumpRequested;
    private float _jumpRequestTimer;
    private CapsuleCollider _playerCollider;

    [SerializeField] private Transform playerCamera;
    [SerializeField] private Transform handsIKPivot;
    [SerializeField] private float lookSpeed = 0.1f;
    [SerializeField] private float lookYLimit = 45.0f;

    private float _rotationY;

    

    [HideInInspector]
    public bool canMove = true;

    private void OnEnable()
    {
        rb = GetComponent<Rigidbody>();
        _playerCollider = GetComponent<CapsuleCollider>();
    }
    void Start()
    {
        

        

        // Lock cursor
        Cursor.lockState = CursorLockMode.Locked;
        Cursor.visible = false;

        _moveSpeed = walkingSpeed;
    }

    /// <summary>
    /// Player and camera rotation. Call every frame (Update): mouse delta is accumulated per rendered frame.
    /// </summary>
    public void HandleLook(Vector2 lookInput)
    {
        if (canMove)
        {
            _rotationY += -lookInput.y * lookSpeed;
            _rotationY = Mathf.Clamp(_rotationY, -lookYLimit, lookYLimit);
            playerCamera.transform.localRotation = Quaternion.Euler(_rotationY, 0, 0);
            handsIKPivot.localRotation = playerCamera.localRotation;
            transform.rotation *= Quaternion.Euler(0, lookInput.x * lookSpeed, 0);
        }
    }

    /// <summary>
    /// Velocity and buffered jump. Call from FixedUpdate so the rigidbody is driven at the physics rate.
    /// </summary>
    public void HandleMovement(Vector2 movementInput)
    {
        _groundIgnoreTimer -= Time.deltaTime;
        bool wasGrounded = _isGrounded;
        ProbeGround(wasGrounded, out Vector3 groundNormal, out float groundGap);

        Vector3 move = (transform.right * movementInput.x + transform.forward * movementInput.y) * _moveSpeed;
        if (_isGrounded)
        {
            // The surface, not the physics solver, sets the vertical speed: otherwise a push from the edge
            // of a neighbouring floor collider is kept and turns into a small hop.
            Vector3 velocity = Vector3.ProjectOnPlane(move, groundNormal).normalized * move.magnitude;
            if (groundGap > GroundGapTolerance)
            {
                velocity += Vector3.down * Mathf.Min(groundGap / Time.deltaTime, maxSnapSpeed);
            }
            // cancel this step's gravity, so it neither presses the capsule into the floor nor slides it down slopes
            rb.linearVelocity = velocity - Physics.gravity * Time.deltaTime;
        }
        else
        {
            float verticalSpeed = rb.linearVelocity.y;
            if (wasGrounded && _groundIgnoreTimer <= 0f)
            {
                // walked off an edge: don't get launched by the speed of climbing a slope
                verticalSpeed = Mathf.Min(verticalSpeed, 0f);
            }
            rb.linearVelocity = move + verticalSpeed * Vector3.up;
        }

        if (_jumpRequested)
        {
            if (_canJump)
            {
                Jump();
            }
            else
            {
                _jumpRequestTimer -= Time.deltaTime;
                if (_jumpRequestTimer <= 0f)
                {
                    _jumpRequested = false;
                }
            }
        } 
    }

    /// <summary>
    /// Looks for the closest surface under the capsule and updates _isGrounded and _canJump.
    /// </summary>
    /// <param name="wasGrounded">A grounded player follows the floor down to groundSnapDistance, an airborne one has to touch it.</param>
    /// <param name="gap">Vertical distance between the capsule and the surface.</param>
    private void ProbeGround(bool wasGrounded, out Vector3 normal, out float gap)
    {
        _isGrounded = false;
        _canJump = false;
        normal = Vector3.up;
        gap = 0f;
        if (_groundIgnoreTimer > 0f)
        {
            return;
        }

        Vector3 scale = transform.lossyScale;
        float radius = _playerCollider.radius * Mathf.Max(Mathf.Abs(scale.x), Mathf.Abs(scale.z));
        float halfHeight = Mathf.Max(_playerCollider.height * Mathf.Abs(scale.y) * 0.5f, radius);
        // narrower than the capsule, so that walls the player leans on are not hit
        float probeRadius = radius * 0.9f;
        Vector3 origin = transform.TransformPoint(_playerCollider.center) + Vector3.down * (halfHeight - radius - GroundProbeLift);
        float maxGap = wasGrounded ? groundSnapDistance : GroundTouchDistance;
        float castDistance = GroundProbeLift + (radius - probeRadius) / MinSupportNormalY + maxGap;

        int hitsNum = Physics.SphereCastNonAlloc(origin, probeRadius, Vector3.down, _groundHits, castDistance,
            Physics.AllLayers, QueryTriggerInteraction.Ignore);
        int closest = -1;
        for (int i = 0; i < hitsNum; i++)
        {
            // distance 0 means the probe started inside the collider and the normal is meaningless
            if (_groundHits[i].distance <= 0f || _groundHits[i].transform.IsChildOf(transform))
            {
                continue;
            }
            if (closest < 0 || _groundHits[i].distance < _groundHits[closest].distance)
            {
                closest = i;
            }
        }
        if (closest < 0 || _groundHits[closest].normal.y < MinSupportNormalY)
        {
            return;
        }

        normal = _groundHits[closest].normal;
        gap = _groundHits[closest].distance - GroundProbeLift - (radius - probeRadius) / normal.y;
        if (gap > maxGap)
        {
            return;
        }
        // steep surfaces can be jumped off, but not walked on
        _canJump = true;
        _isGrounded = Vector3.Angle(normal, Vector3.up) <= maxSlopeAngle;
    }

    public void OnSprintButtonStateChanged(bool isPressed)
    {
        if(isPressed)
        {
            _moveSpeed = sprintSpeed;
        }
        else
        {
            _moveSpeed = walkingSpeed;
        }
    }

    public void OnJumpButtonPressed()
    {
        if (_canJump)
        {
            Jump();
        }
        else
        {
            _jumpRequested = true;
            _jumpRequestTimer = jumpRequestMaxTime;
        }
    }

    private void Jump()
    {
        rb.linearVelocity = new Vector3(rb.linearVelocity.x, jumpSpeed, rb.linearVelocity.z);
        _jumpRequested = false;
        _jumpRequestTimer = 0f;
        // let the player leave the ground before sticking to it again
        _groundIgnoreTimer = JumpGroundIgnoreTime;
        _isGrounded = false;
        _canJump = false;
    }

    [Button]
    void SetPos()
    {
        print("SetPos");
        transform.position = FindAnyObjectByType<NetworkStartPosition>().transform.position;
    }
}
