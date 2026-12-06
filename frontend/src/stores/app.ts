import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getNotifications, markNotificationRead } from '@/api/dashboard'
import type { NotificationDTO } from '@/types/dashboard'
import type { Zone } from '@/types/ontology'

export const useAppStore = defineStore('app', () => {
  const sidebarCollapsed = ref(false)
  const notifications = ref<NotificationDTO[]>([])
  const currentZone = ref<Zone>('production')
  const theme = ref<'light'>('light')
  const globalSearchOpen = ref(false)

  const unreadCount = computed(() => notifications.value.filter((item) => !item.read).length)

  function toggleSidebar(): void {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }

  function setSidebar(value: boolean): void {
    sidebarCollapsed.value = value
  }

  function setZone(zone: Zone): void {
    currentZone.value = zone
  }

  function toggleSearch(open?: boolean): void {
    globalSearchOpen.value = open ?? !globalSearchOpen.value
  }

  async function fetchNotifications(): Promise<void> {
    const result = await getNotifications()
    notifications.value = result.items
  }

  async function readNotification(id: string): Promise<void> {
    const result = await markNotificationRead(id)
    notifications.value = result.items
  }

  return {
    sidebarCollapsed,
    notifications,
    currentZone,
    theme,
    globalSearchOpen,
    unreadCount,
    toggleSidebar,
    setSidebar,
    setZone,
    toggleSearch,
    fetchNotifications,
    readNotification,
  }
})
