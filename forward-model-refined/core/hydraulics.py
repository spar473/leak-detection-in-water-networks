"""
Hydraulic physics - head-loss and flow equations.

This module implements physical equations for water flow in pipes:
  - Hazen-Williams head-loss model
  - Continuity constraint
  - Residual computation for iterative solver
"""

import numpy as np


class HeadLossModel:
    """
    Hazen-Williams head-loss model for water pipes.
    
    Head loss formula:
        h_f = 10.67 * C^-1.852 * L * Q^1.852 / D^4.87
    
    Simplified form (using resistance coefficient r):
        h_f = r * |Q|^1.852 * sign(Q)
    
    where:
        C: Hazen-Williams roughness coefficient (~130 for new pipes)
        L: pipe length [m]
        D: pipe diameter [mm]
        Q: flow rate [m³/s]
    """
    
    ALPHA = 1.852  # Hazen-Williams exponent
    K = 10.67      # Hazen-Williams constant
    
    @staticmethod
    def compute_resistance_coefficient(roughness, diameter, length):
        """
        Compute resistance coefficient for Hazen-Williams.
        
        Args:
            roughness (float or np.ndarray): Roughness coefficient C
            diameter (float or np.ndarray): Pipe diameter [mm]
            length (float or np.ndarray): Pipe length [m]
            
        Returns:
            np.ndarray: Resistance coefficient r
        """
        # Convert diameter from mm to m
        d_m = diameter / 1000.0
        
        r = HeadLossModel.K * np.power(roughness, -1.852) * length / np.power(d_m, 4.87)
        return r
    
    @staticmethod
    def head_loss(q, r):
        """
        Compute head loss for a pipe given flow and resistance.
        
        h_f = r * |q|^alpha * sign(q)
        
        Args:
            q (float or np.ndarray): Flow rate [m³/s]
            r (float or np.ndarray): Resistance coefficient
            
        Returns:
            np.ndarray: Head loss [m]
        """
        alpha = HeadLossModel.ALPHA
        return r * np.power(np.abs(q), alpha) * np.sign(q)
    
    @staticmethod
    def head_loss_derivative(q, r):
        """
        Compute derivative of head loss w.r.t. flow.
        
        dh_f/dq = r * alpha * |q|^(alpha-1)
        
        Args:
            q (float or np.ndarray): Flow rate [m³/s]
            r (float or np.ndarray): Resistance coefficient
            
        Returns:
            np.ndarray: dh_f/dq
        """
        alpha = HeadLossModel.ALPHA
        # Avoid division by zero near q=0 with small threshold
        q_abs = np.abs(q)
        q_abs = np.where(q_abs < 1e-10, 1e-10, q_abs)
        
        return r * alpha * np.power(q_abs, alpha - 1)


class ContinuityConstraint:
    """
    Continuity equation: flow conservation at each node.
    
    Flow in - Flow out = Demand (including leaks)
    Or: B @ q = d  (where B is incidence matrix)
    """
    
    @staticmethod
    def residual(B, q, demands):
        """
        Compute continuity residual: B @ q - d
        
        Args:
            B (sparse matrix): Incidence matrix (num_nodes × num_edges)
            q (np.ndarray): Pipe flows [m³/s]
            demands (np.ndarray): Nodal demands [m³/s]
            
        Returns:
            np.ndarray: Continuity residual
        """
        return B @ q - demands


class HydraulicEquations:
    """
    Combined hydraulic equations for network analysis.
    
    System to solve:
        1. Continuity: B @ q = d
        2. Energy: loop head losses sum to zero
        
    For a small system, we solve:
        F(h) = A_12 @ h + head_loss(q(h)) = 0
    """
    
    @staticmethod
    def compute_head_loss_vector(q, resistance):
        """
        Compute head loss for all pipes.
        
        Args:
            q (np.ndarray): Flow vector
            resistance (np.ndarray): Resistance coefficients
            
        Returns:
            np.ndarray: Head loss vector
        """
        return HeadLossModel.head_loss(q, resistance)
    
    @staticmethod
    def compute_head_loss_jacobian(q, resistance):
        """
        Compute Jacobian (derivative) of head loss.
        
        For diagonal Jacobian:
            diag(r * alpha * |q|^(alpha-1))
        
        Args:
            q (np.ndarray): Flow vector
            resistance (np.ndarray): Resistance coefficients
            
        Returns:
            np.ndarray: Diagonal of Jacobian
        """
        return HeadLossModel.head_loss_derivative(q, resistance)
