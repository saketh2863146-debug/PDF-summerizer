"""
Database Models for Execution History and State Management
"""
from sqlalchemy import Column, String, DateTime, JSON, Integer, Text, ForeignKey, Boolean, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

Base = declarative_base()


class ExecutionStatusEnum(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class TicketExecution(Base):
    """Execution history for Jira tickets"""
    __tablename__ = "ticket_executions"
    
    id = Column(String, primary_key=True)
    ticket_id = Column(String, nullable=False, index=True)
    ticket_title = Column(String)
    project_key = Column(String)
    sprint_id = Column(String)
    
    status = Column(Enum(ExecutionStatusEnum), default=ExecutionStatusEnum.PENDING)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    # Reasoning and planning
    requirements_analysis = Column(JSON)
    implementation_plan = Column(JSON)
    impacted_repos = Column(JSON)
    impacted_files = Column(JSON)
    
    # Execution details
    execution_steps = Column(JSON)
    errors = Column(JSON)
    
    # PR/MR information
    pr_url = Column(String, nullable=True)
    pr_id = Column(String, nullable=True)
    pr_status = Column(String, nullable=True)
    
    # Relations
    code_changes = relationship("CodeChange", back_populates="execution")
    test_results = relationship("TestResult", back_populates="execution")


class CodeChange(Base):
    """Individual code modifications"""
    __tablename__ = "code_changes"
    
    id = Column(String, primary_key=True)
    execution_id = Column(String, ForeignKey("ticket_executions.id"))
    
    repo_name = Column(String)
    file_path = Column(String)
    change_type = Column(String)  # create, modify, delete
    
    old_content = Column(Text, nullable=True)
    new_content = Column(Text, nullable=True)
    diff = Column(Text, nullable=True)
    
    reasoning = Column(Text)
    validated = Column(Boolean, default=False)
    validation_errors = Column(JSON, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relations
    execution = relationship("TicketExecution", back_populates="code_changes")


class TestResult(Base):
    """Test execution results"""
    __tablename__ = "test_results"
    
    id = Column(String, primary_key=True)
    execution_id = Column(String, ForeignKey("ticket_executions.id"))
    
    repo_name = Column(String)
    test_type = Column(String)  # unit, integration, lint
    test_name = Column(String)
    
    passed = Column(Boolean)
    error_message = Column(Text, nullable=True)
    stdout = Column(Text, nullable=True)
    stderr = Column(Text, nullable=True)
    
    duration_seconds = Column(Integer)
    ran_at = Column(DateTime, default=datetime.utcnow)
    
    # Relations
    execution = relationship("TicketExecution", back_populates="test_results")


class RepositoryAnalysis(Base):
    """Cached repository analysis results"""
    __tablename__ = "repository_analysis"
    
    id = Column(String, primary_key=True)
    repo_name = Column(String, unique=True)
    repo_url = Column(String)
    
    architecture = Column(JSON)
    dependencies = Column(JSON)
    file_structure = Column(JSON)
    functions_and_classes = Column(JSON)
    
    analyzed_at = Column(DateTime, default=datetime.utcnow)
    cached_until = Column(DateTime)


class AIReasoningTrace(Base):
    """AI reasoning and decision traces"""
    __tablename__ = "ai_reasoning_traces"
    
    id = Column(String, primary_key=True)
    execution_id = Column(String, ForeignKey("ticket_executions.id"))
    
    stage = Column(String)  # analysis, planning, implementation, validation
    prompt = Column(Text)
    response = Column(Text)
    reasoning_chain = Column(JSON)
    
    created_at = Column(DateTime, default=datetime.utcnow)
