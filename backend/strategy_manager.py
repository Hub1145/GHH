"""
Strategy Management System for AlgoBridge Trading Platform
Handles strategy discovery, validation, and execution.
"""

import os
import importlib
import logging
from typing import Dict, List, Any, Optional, Type
from dataclasses import dataclass
import inspect

logger = logging.getLogger(__name__)

@dataclass
class StrategyInfo:
    """Information about a trading strategy."""
    name: str
    class_name: str
    module_name: str
    description: str
    parameters: Dict[str, Any]
    file_path: str

class StrategyManager:
    """Manages trading strategies and their execution."""
    
    def __init__(self, strategies_dir: str = "strategies"):
        self.strategies_dir = strategies_dir
        self.strategies: Dict[str, StrategyInfo] = {}
        self.strategy_classes: Dict[str, Type] = {}
        self.logger = logger
        self._discover_strategies()
    
    def _discover_strategies(self):
        """Discover all available strategies in the strategies directory."""
        try:
            if not os.path.exists(self.strategies_dir):
                self.logger.error(f"Strategies directory not found: {self.strategies_dir}")
                return
            
            for file_name in os.listdir(self.strategies_dir):
                if file_name.endswith('.py') and not file_name.startswith('__'):
                    self._load_strategy_from_file(file_name)
                    
            self.logger.info(f"Discovered {len(self.strategies)} strategies")
            
        except Exception as e:
            self.logger.error(f"Error discovering strategies: {str(e)}")
    
    def _load_strategy_from_file(self, file_name: str):
        """Load a strategy from a Python file."""
        try:
            module_name = file_name[:-3]  # Remove .py extension
            module_path = f"{self.strategies_dir}.{module_name}"
            
            # Import the module
            spec = importlib.util.spec_from_file_location(
                module_name, 
                os.path.join(self.strategies_dir, file_name)
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            # Find strategy classes
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if (inspect.isclass(attr) and 
                    hasattr(attr, 'get_parameters_definition') and
                    (hasattr(attr, 'run_backtest') or hasattr(attr, 'backtest'))):
                    
                    self._register_strategy(attr, module_name, file_name)
                    
        except Exception as e:
            self.logger.error(f"Error loading strategy from {file_name}: {str(e)}")
    
    def _register_strategy(self, strategy_class: Type, module_name: str, file_name: str):
        """Register a discovered strategy."""
        try:
            # Get strategy information
            strategy_id = f"{module_name}_{strategy_class.__name__}"
            
            # Get parameters definition
            parameters = {}
            if hasattr(strategy_class, 'get_parameters_definition'):
                parameters = strategy_class.get_parameters_definition()
            
            # Create strategy info
            strategy_info = StrategyInfo(
                name=getattr(strategy_class, '__name__', strategy_class.__name__),
                class_name=strategy_class.__name__,
                module_name=module_name,
                description=getattr(strategy_class, '__doc__', '') or f"Strategy from {file_name}",
                parameters=parameters,
                file_path=os.path.join(self.strategies_dir, file_name)
            )
            
            self.strategies[strategy_id] = strategy_info
            self.strategy_classes[strategy_id] = strategy_class
            
            self.logger.info(f"Registered strategy: {strategy_id}")
            
        except Exception as e:
            self.logger.error(f"Error registering strategy {strategy_class.__name__}: {str(e)}")
    
    def get_all_strategies(self) -> Dict[str, Dict[str, Any]]:
        """Get information about all available strategies."""
        result = {}
        for strategy_id, info in self.strategies.items():
            result[strategy_id] = {
                'id': strategy_id,
                'name': info.name,
                'class_name': info.class_name,
                'description': info.description,
                'parameters': info.parameters
            }
        return result
    
    def get_strategy_info(self, strategy_id: str) -> Optional[StrategyInfo]:
        """Get information about a specific strategy."""
        return self.strategies.get(strategy_id)
    
    def validate_strategy_parameters(self, strategy_id: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and normalize strategy parameters."""
        if strategy_id not in self.strategy_classes:
            raise ValueError(f"Strategy not found: {strategy_id}")
        
        strategy_class = self.strategy_classes[strategy_id]
        
        if hasattr(strategy_class, 'validate_parameters'):
            return strategy_class.validate_parameters(parameters)
        
        # Basic validation if no custom validator
        strategy_info = self.strategies[strategy_id]
        validated = {}
        
        for param_name, param_def in strategy_info.parameters.items():
            value = parameters.get(param_name, param_def.get('default'))
            
            # Type conversion
            param_type = param_def.get('type', 'string')
            if param_type == 'int':
                value = int(value)
            elif param_type == 'float':
                value = float(value)
            elif param_type == 'bool':
                value = bool(value)
            
            # Range validation
            if 'min' in param_def and value < param_def['min']:
                raise ValueError(f"Parameter {param_name} below minimum: {param_def['min']}")
            if 'max' in param_def and value > param_def['max']:
                raise ValueError(f"Parameter {param_name} above maximum: {param_def['max']}")
            
            validated[param_name] = value
        
        return validated
    
    def create_strategy_instance(self, strategy_id: str, symbol: str, timeframe: str, 
                               db_session=None, user_sub_obj=None, **parameters):
        """Create an instance of a strategy."""
        if strategy_id not in self.strategy_classes:
            raise ValueError(f"Strategy not found: {strategy_id}")
        
        strategy_class = self.strategy_classes[strategy_id]
        
        # Validate parameters
        validated_params = self.validate_strategy_parameters(strategy_id, parameters)
        
        # Create instance
        return strategy_class(
            symbol=symbol,
            timeframe=timeframe,
            db_session=db_session,
            user_sub_obj=user_sub_obj,
            **validated_params
        )

# Global strategy manager instance
strategy_manager = StrategyManager()