import axios, { AxiosResponse } from 'axios'

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

// Create axios instance
const api = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor to add auth token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('authToken')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor to handle errors
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('authToken')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

// Types
export interface User {
  id: number
  email: string
  username: string
  display_name: string
  avatar_url?: string
  bio?: string
  location?: string
  website?: string
  is_verified: boolean
  created_at: string
  followers_count?: number
  following_count?: number
  posts_count?: number
}

export interface Post {
  id: number
  content: string
  media_urls?: string[]
  author_id: number
  group_id?: number
  bot_id?: number
  is_pinned: boolean
  created_at: string
  updated_at: string
  likes_count?: number
  comments_count?: number
  author: User
  is_liked?: boolean
}

export interface Comment {
  id: number
  content: string
  author_id: number
  post_id: number
  parent_id?: number
  created_at: string
  updated_at: string
  author: User
  replies?: Comment[]
}

export interface Group {
  id: number
  name: string
  description?: string
  avatar_url?: string
  cover_url?: string
  is_private: boolean
  creator_id: number
  created_at: string
  members_count?: number
  posts_count?: number
}

export interface Bot {
  id: number
  name: string
  description?: string
  avatar_url?: string
  specialization: string
  personality?: Record<string, any>
  model_config?: Record<string, any>
  is_active: boolean
  is_global: boolean
  creator_id: number
  group_id?: number
  created_at: string
}

export interface Conversation {
  id: number
  user_id: number
  bot_id: number
  title?: string
  created_at: string
  updated_at: string
  bot: Bot
  message_count?: number
}

export interface Message {
  id: number
  content: string
  role: 'user' | 'assistant'
  conversation_id: number
  created_at: string
}

export interface Product {
  id: number
  name: string
  description?: string
  price: number
  currency: string
  images?: string[]
  category?: string
  seller_id: number
  group_id?: number
  is_available: boolean
  created_at: string
  updated_at: string
  seller: User
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  per_page: number
  pages: number
}

// Auth API
export const authAPI = {
  register: (userData: {
    email: string
    username: string
    display_name: string
    firebase_uid?: string
  }) => api.post<User>('/auth/register', userData),

  getMe: () => api.get<User>('/auth/me'),

  updateMe: (userData: Partial<User>) => api.put<User>('/auth/me', userData),
}

// Users API
export const usersAPI = {
  getUser: (userId: number) => api.get<User>(`/users/${userId}`),

  getUserPosts: (userId: number, page = 1, per_page = 20) =>
    api.get<PaginatedResponse<Post>>(`/users/${userId}/posts`, {
      params: { page, per_page },
    }),

  followUser: (userId: number) => api.post(`/users/${userId}/follow`),

  unfollowUser: (userId: number) => api.delete(`/users/${userId}/follow`),

  getFollowers: (userId: number, page = 1, per_page = 20) =>
    api.get<User[]>(`/users/${userId}/followers`, {
      params: { page, per_page },
    }),

  getFollowing: (userId: number, page = 1, per_page = 20) =>
    api.get<User[]>(`/users/${userId}/following`, {
      params: { page, per_page },
    }),

  searchUsers: (query: string, page = 1, per_page = 20) =>
    api.get<User[]>('/users/search/', {
      params: { q: query, page, per_page },
    }),
}

// Posts API
export const postsAPI = {
  createPost: (postData: {
    content: string
    group_id?: number
    media_urls?: string[]
  }) => api.post<Post>('/posts/', postData),

  getPosts: (page = 1, per_page = 20, group_id?: number) =>
    api.get<PaginatedResponse<Post>>('/posts/', {
      params: { page, per_page, group_id },
    }),

  getPost: (postId: number) => api.get<Post>(`/posts/${postId}`),

  updatePost: (postId: number, postData: { content?: string; is_pinned?: boolean }) =>
    api.put<Post>(`/posts/${postId}`, postData),

  deletePost: (postId: number) => api.delete(`/posts/${postId}`),

  likePost: (postId: number) => api.post(`/posts/${postId}/like`),

  unlikePost: (postId: number) => api.delete(`/posts/${postId}/like`),

  getComments: (postId: number, page = 1, per_page = 20) =>
    api.get<Comment[]>(`/posts/${postId}/comments`, {
      params: { page, per_page },
    }),

  createComment: (postId: number, commentData: {
    content: string
    parent_id?: number
  }) => api.post<Comment>(`/posts/${postId}/comments`, commentData),
}

// Groups API
export const groupsAPI = {
  createGroup: (groupData: {
    name: string
    description?: string
    is_private?: boolean
  }) => api.post<Group>('/groups/', groupData),

  getGroups: (search?: string, is_private?: boolean, page = 1, per_page = 20) =>
    api.get<Group[]>('/groups/', {
      params: { search, is_private, page, per_page },
    }),

  getGroup: (groupId: number) => api.get<Group>(`/groups/${groupId}`),

  updateGroup: (groupId: number, groupData: {
    name?: string
    description?: string
    is_private?: boolean
    avatar_url?: string
    cover_url?: string
  }) => api.put<Group>(`/groups/${groupId}`, groupData),

  deleteGroup: (groupId: number) => api.delete(`/groups/${groupId}`),

  joinGroup: (groupId: number) => api.post(`/groups/${groupId}/join`),

  leaveGroup: (groupId: number) => api.delete(`/groups/${groupId}/leave`),

  getMembers: (groupId: number, page = 1, per_page = 20) =>
    api.get<User[]>(`/groups/${groupId}/members`, {
      params: { page, per_page },
    }),

  getMyGroups: (page = 1, per_page = 20) =>
    api.get<Group[]>('/groups/my-groups', {
      params: { page, per_page },
    }),

  inviteUser: (groupId: number, userId: number) =>
    api.post(`/groups/${groupId}/invite/${userId}`),
}

// Bots API
export const botsAPI = {
  createBot: (botData: {
    name: string
    description?: string
    specialization: string
    personality?: Record<string, any>
    model_config?: Record<string, any>
    is_global?: boolean
    group_id?: number
  }) => api.post<Bot>('/bots/', botData),

  getBots: (specialization?: string, group_id?: number, is_global?: boolean, page = 1, per_page = 20) =>
    api.get<Bot[]>('/bots/', {
      params: { specialization, group_id, is_global, page, per_page },
    }),

  getBot: (botId: number) => api.get<Bot>(`/bots/${botId}`),

  updateBot: (botId: number, botData: {
    name?: string
    description?: string
    personality?: Record<string, any>
    model_config?: Record<string, any>
    is_active?: boolean
    avatar_url?: string
  }) => api.put<Bot>(`/bots/${botId}`, botData),

  deleteBot: (botId: number) => api.delete(`/bots/${botId}`),

  createConversation: (botId: number, conversationData: {
    title?: string
  }) => api.post<Conversation>(`/bots/${botId}/conversations`, conversationData),

  getConversations: (page = 1, per_page = 20) =>
    api.get<Conversation[]>('/bots/conversations', {
      params: { page, per_page },
    }),

  getMessages: (conversationId: number, page = 1, per_page = 50) =>
    api.get<Message[]>(`/bots/conversations/${conversationId}/messages`, {
      params: { page, per_page },
    }),

  sendMessage: (conversationId: number, messageData: {
    content: string
  }) => api.post<Message>(`/bots/conversations/${conversationId}/messages`, messageData),

  generatePost: (botId: number, prompt: string) =>
    api.post(`/bots/${botId}/generate-post`, null, {
      params: { prompt },
    }),
}

// Marketplace API
export const marketplaceAPI = {
  createProduct: (productData: {
    name: string
    description?: string
    price: number
    currency?: string
    category?: string
    group_id?: number
    images?: string[]
  }) => api.post<Product>('/marketplace/', productData),

  getProducts: (
    category?: string,
    group_id?: number,
    min_price?: number,
    max_price?: number,
    search?: string,
    page = 1,
    per_page = 20
  ) =>
    api.get<PaginatedResponse<Product>>('/marketplace/', {
      params: { category, group_id, min_price, max_price, search, page, per_page },
    }),

  getProduct: (productId: number) => api.get<Product>(`/marketplace/${productId}`),

  updateProduct: (productId: number, productData: {
    name?: string
    description?: string
    price?: number
    category?: string
    is_available?: boolean
    images?: string[]
  }) => api.put<Product>(`/marketplace/${productId}`, productData),

  deleteProduct: (productId: number) => api.delete(`/marketplace/${productId}`),

  getCategories: () => api.get<string[]>('/marketplace/categories/'),

  getMyProducts: (page = 1, per_page = 20) =>
    api.get<Product[]>('/marketplace/my-products/', {
      params: { page, per_page },
    }),

  toggleAvailability: (productId: number) =>
    api.patch(`/marketplace/${productId}/toggle-availability`),

  getSellerProducts: (sellerId: number, page = 1, per_page = 20) =>
    api.get<Product[]>(`/marketplace/seller/${sellerId}/products`, {
      params: { page, per_page },
    }),
}

export default api
