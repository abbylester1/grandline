// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {PoolId} from "@uniswap/v4-core/src/types/PoolId.sol";

/// @title BattleManager
/// @notice Source of truth for GRANDLINE battle state and rules. The hook and executors read from here.
/// @dev Rules are fixed at creation and can never change. A COMPLETED battle is immutable.
contract BattleManager {
    enum Status {
        CREATED,
        CREWS_REGISTERED,
        ACTIVE,
        SETTLING,
        COMPLETED
    }

    struct Rules {
        PoolId poolId; // the single approved pool
        // Max exact-input amount per swap, in base units of the INPUT token. One cap per direction because the two
        // tokens can have different decimals (USDC 6, WETH 18): a single raw cap would block one side entirely.
        uint256 maxAmount0In; // selling currency0 (zeroForOne)
        uint256 maxAmount1In; // selling currency1
        uint64 duration; // seconds; trading window is [startTime, startTime + duration)
    }

    struct Battle {
        Rules rules;
        Status status;
        uint64 startTime;
        uint64 endTime;
        bytes32 crewA;
        bytes32 crewB;
    }

    /// @notice What a finished battle committed on-chain: the winning crew (0 = exact tie) and a hash of the full result
    ///         (final balances, valuation prices) published by the API, so anyone can check the API's numbers against it.
    struct Result {
        bytes32 winner;
        bytes32 resultHash;
        uint64 completedAt;
    }

    uint8 public constant CREWS_REQUIRED = 2;

    /// @notice Creates, registers and starts battles. Never needs to be a hot key on a server.
    address public immutable admin;
    /// @notice May only close battles (endBattle, completeBattle). Safe to hold on the API server: it cannot create or
    ///         start battles, move funds, or change rules. The admin can rotate it.
    address public settler;
    uint256 public battleCount;

    mapping(uint256 => Battle) private _battles;
    mapping(uint256 => mapping(bytes32 => address)) public crewExecutor; // battleId => crewId => executor
    mapping(uint256 => uint8) public crewCount;
    mapping(uint256 => Result) public resultOf;
    /// @notice Battles an executor is registered in that are not yet COMPLETED. Withdrawals need this to be 0.
    mapping(address => uint256) public openBattlesOf;

    event BattleCreated(uint256 indexed battleId, PoolId indexed poolId, uint256 maxAmount0In, uint256 maxAmount1In, uint64 duration);
    event CrewRegistered(uint256 indexed battleId, bytes32 indexed crewId, address executor);
    event BattleStarted(uint256 indexed battleId, uint64 startTime, uint64 endTime);
    event BattleSettling(uint256 indexed battleId);
    event BattleCompleted(uint256 indexed battleId, bytes32 indexed winner, bytes32 resultHash);
    event SettlerChanged(address indexed settler);

    error NotAdmin();
    error NotSettler();
    error InvalidResult();
    error WrongStatus(Status actual);
    error InvalidRules();
    error InvalidCrew();
    error CrewAlreadyRegistered();
    error ExecutorAlreadyUsed();
    error UnknownBattle();
    error WindowNotElapsed();

    constructor(address _admin, address _settler) {
        admin = _admin;
        settler = _settler;
        emit SettlerChanged(_settler);
    }

    /// @dev The admin may also close battles, so a lost settler key never strands a battle.
    modifier onlySettler() {
        if (msg.sender != settler && msg.sender != admin) revert NotSettler();
        _;
    }

    function setSettler(address newSettler) external {
        if (msg.sender != admin) revert NotAdmin();
        settler = newSettler;
        emit SettlerChanged(newSettler);
    }

    modifier onlyAdmin() {
        if (msg.sender != admin) revert NotAdmin();
        _;
    }

    function createBattle(Rules calldata rules) external onlyAdmin returns (uint256 battleId) {
        if (rules.maxAmount0In == 0 || rules.maxAmount1In == 0 || rules.duration == 0) revert InvalidRules();
        battleId = ++battleCount;
        _battles[battleId].rules = rules;
        _battles[battleId].status = Status.CREATED;
        emit BattleCreated(battleId, rules.poolId, rules.maxAmount0In, rules.maxAmount1In, rules.duration);
    }

    /// @notice Register a crew and the single executor contract allowed to trade for it.
    function registerCrew(uint256 battleId, bytes32 crewId, address executor) external onlyAdmin {
        Battle storage b = _get(battleId);
        if (b.status != Status.CREATED) revert WrongStatus(b.status);
        if (crewId == bytes32(0) || executor == address(0)) revert InvalidCrew();
        if (crewExecutor[battleId][crewId] != address(0)) revert CrewAlreadyRegistered();

        uint8 n = crewCount[battleId];
        if (n == 1) {
            if (b.crewA == crewId) revert CrewAlreadyRegistered();
            if (crewExecutor[battleId][b.crewA] == executor) revert ExecutorAlreadyUsed();
            b.crewB = crewId;
        } else {
            b.crewA = crewId;
        }
        crewExecutor[battleId][crewId] = executor;
        crewCount[battleId] = n + 1;
        openBattlesOf[executor] += 1;
        emit CrewRegistered(battleId, crewId, executor);

        if (n + 1 == CREWS_REQUIRED) b.status = Status.CREWS_REGISTERED;
    }

    function startBattle(uint256 battleId) external onlyAdmin {
        Battle storage b = _get(battleId);
        if (b.status != Status.CREWS_REGISTERED) revert WrongStatus(b.status);
        b.status = Status.ACTIVE;
        b.startTime = uint64(block.timestamp);
        b.endTime = uint64(block.timestamp) + b.rules.duration;
        emit BattleStarted(battleId, b.startTime, b.endTime);
    }

    /// @notice Stop accepting trades. Allowed only after the window has elapsed.
    function endBattle(uint256 battleId) external onlySettler {
        Battle storage b = _get(battleId);
        if (b.status != Status.ACTIVE) revert WrongStatus(b.status);
        if (block.timestamp < b.endTime) revert WindowNotElapsed();
        b.status = Status.SETTLING;
        emit BattleSettling(battleId);
    }

    /// @notice Finalize after off-chain reconciliation and commit the result. Terminal.
    /// @param winner crewA, crewB, or bytes32(0) for an exact tie.
    /// @param resultHash keccak256 of the canonical result JSON the API publishes; must be non-zero.
    function completeBattle(uint256 battleId, bytes32 winner, bytes32 resultHash) external onlySettler {
        Battle storage b = _get(battleId);
        if (b.status != Status.SETTLING) revert WrongStatus(b.status);
        if (resultHash == bytes32(0) || (winner != bytes32(0) && winner != b.crewA && winner != b.crewB)) revert InvalidResult();
        b.status = Status.COMPLETED;
        resultOf[battleId] = Result(winner, resultHash, uint64(block.timestamp));
        // Both crews are registered (status passed CREWS_REGISTERED), so both executors are released here.
        openBattlesOf[crewExecutor[battleId][b.crewA]] -= 1;
        openBattlesOf[crewExecutor[battleId][b.crewB]] -= 1;
        emit BattleCompleted(battleId, winner, resultHash);
    }

    // ---- views used by the hook and executors ----

    function getBattle(uint256 battleId) external view returns (Battle memory) {
        return _get(battleId);
    }

    function statusOf(uint256 battleId) external view returns (Status) {
        return _get(battleId).status;
    }

    /// @notice True only while ACTIVE and inside the trading window.
    function isTradingOpen(uint256 battleId) public view returns (bool) {
        Battle storage b = _get(battleId);
        return b.status == Status.ACTIVE && block.timestamp >= b.startTime && block.timestamp < b.endTime;
    }

    function isExecutorFor(uint256 battleId, bytes32 crewId, address executor) external view returns (bool) {
        return executor != address(0) && crewExecutor[battleId][crewId] == executor;
    }

    function rulesOf(uint256 battleId) external view returns (Rules memory) {
        return _get(battleId).rules;
    }

    function _get(uint256 battleId) internal view returns (Battle storage b) {
        b = _battles[battleId];
        if (battleId == 0 || battleId > battleCount) revert UnknownBattle();
    }
}
