#!/bin/bash

# OpenFace Deployment Script
# This script handles the deployment of the OpenFace application

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="openface"
DOCKER_COMPOSE_FILE="infra/docker-compose.yml"
ENV_FILE=".env"

# Functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if Docker and Docker Compose are installed
check_dependencies() {
    log_info "Checking dependencies..."
    
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed. Please install Docker first."
        exit 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose is not installed. Please install Docker Compose first."
        exit 1
    fi
    
    log_success "Dependencies check passed"
}

# Create environment file if it doesn't exist
create_env_file() {
    if [ ! -f "$ENV_FILE" ]; then
        log_info "Creating environment file..."
        cat > "$ENV_FILE" << EOF
# Database Configuration
DATABASE_URL=postgresql://openface_user:openface_password@postgres:5432/openface_db
REDIS_URL=redis://:openface_redis_password@redis:6379

# Security
SECRET_KEY=your-super-secret-key-here-change-in-production-$(openssl rand -hex 32)

# Firebase Configuration (Optional - for authentication)
FIREBASE_PROJECT_ID=
FIREBASE_PRIVATE_KEY=
FIREBASE_CLIENT_EMAIL=
NEXT_PUBLIC_FIREBASE_API_KEY=
NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=
NEXT_PUBLIC_FIREBASE_PROJECT_ID=
NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET=
NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID=
NEXT_PUBLIC_FIREBASE_APP_ID=

# AI Configuration (Optional)
OPENAI_API_KEY=
HUGGINGFACE_API_KEY=

# Application Configuration
NEXT_PUBLIC_API_URL=http://localhost:8000
EOF
        log_success "Environment file created at $ENV_FILE"
        log_warning "Please update the environment variables in $ENV_FILE before proceeding"
    else
        log_info "Environment file already exists"
    fi
}

# Build and start services
deploy() {
    log_info "Starting deployment..."
    
    # Stop existing services
    log_info "Stopping existing services..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" down
    
    # Build and start services
    log_info "Building and starting services..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" up --build -d
    
    # Wait for services to be ready
    log_info "Waiting for services to be ready..."
    sleep 30
    
    # Check service health
    check_services
    
    log_success "Deployment completed successfully!"
    show_access_info
}

# Check if services are running
check_services() {
    log_info "Checking service health..."
    
    services=("postgres" "redis" "backend" "frontend" "nginx")
    
    for service in "${services[@]}"; do
        if docker-compose -f "$DOCKER_COMPOSE_FILE" ps | grep -q "${PROJECT_NAME}_${service}.*Up"; then
            log_success "$service is running"
        else
            log_error "$service is not running"
            docker-compose -f "$DOCKER_COMPOSE_FILE" logs "$service"
        fi
    done
}

# Show access information
show_access_info() {
    log_info "Access Information:"
    echo ""
    echo "🌐 Frontend: http://localhost"
    echo "🔧 API Documentation: http://localhost/api/docs"
    echo "📊 API Health Check: http://localhost/health"
    echo ""
    echo "Database Connection:"
    echo "  Host: localhost"
    echo "  Port: 5432"
    echo "  Database: openface_db"
    echo "  User: openface_user"
    echo ""
    echo "Redis Connection:"
    echo "  Host: localhost"
    echo "  Port: 6379"
    echo ""
}

# Show logs
show_logs() {
    service=${1:-}
    if [ -z "$service" ]; then
        docker-compose -f "$DOCKER_COMPOSE_FILE" logs -f
    else
        docker-compose -f "$DOCKER_COMPOSE_FILE" logs -f "$service"
    fi
}

# Stop services
stop() {
    log_info "Stopping services..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" down
    log_success "Services stopped"
}

# Clean up (remove containers, networks, volumes)
cleanup() {
    log_warning "This will remove all containers, networks, and volumes. Are you sure? (y/N)"
    read -r response
    if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
        log_info "Cleaning up..."
        docker-compose -f "$DOCKER_COMPOSE_FILE" down -v --remove-orphans
        docker system prune -f
        log_success "Cleanup completed"
    else
        log_info "Cleanup cancelled"
    fi
}

# Backup database
backup_db() {
    timestamp=$(date +%Y%m%d_%H%M%S)
    backup_file="backup_${timestamp}.sql"
    
    log_info "Creating database backup..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" exec postgres pg_dump -U openface_user openface_db > "$backup_file"
    log_success "Database backup created: $backup_file"
}

# Restore database
restore_db() {
    backup_file=$1
    if [ -z "$backup_file" ]; then
        log_error "Please specify backup file"
        exit 1
    fi
    
    if [ ! -f "$backup_file" ]; then
        log_error "Backup file not found: $backup_file"
        exit 1
    fi
    
    log_warning "This will overwrite the current database. Are you sure? (y/N)"
    read -r response
    if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
        log_info "Restoring database from $backup_file..."
        docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T postgres psql -U openface_user openface_db < "$backup_file"
        log_success "Database restored"
    else
        log_info "Restore cancelled"
    fi
}

# Show help
show_help() {
    echo "OpenFace Deployment Script"
    echo ""
    echo "Usage: $0 [COMMAND]"
    echo ""
    echo "Commands:"
    echo "  deploy      Build and deploy the application"
    echo "  stop        Stop all services"
    echo "  restart     Restart all services"
    echo "  logs        Show logs (optionally specify service name)"
    echo "  status      Show service status"
    echo "  cleanup     Remove all containers, networks, and volumes"
    echo "  backup      Create database backup"
    echo "  restore     Restore database from backup file"
    echo "  help        Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 deploy"
    echo "  $0 logs backend"
    echo "  $0 restore backup_20240101_120000.sql"
    echo ""
}

# Main script logic
case "${1:-}" in
    "deploy")
        check_dependencies
        create_env_file
        deploy
        ;;
    "stop")
        stop
        ;;
    "restart")
        stop
        sleep 5
        deploy
        ;;
    "logs")
        show_logs "$2"
        ;;
    "status")
        check_services
        ;;
    "cleanup")
        cleanup
        ;;
    "backup")
        backup_db
        ;;
    "restore")
        restore_db "$2"
        ;;
    "help"|"--help"|"-h")
        show_help
        ;;
    *)
        log_error "Unknown command: ${1:-}"
        echo ""
        show_help
        exit 1
        ;;
esac
