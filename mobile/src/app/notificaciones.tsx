import { Link, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { resolveMobileReportAuth } from '@/services/report-session';
import { listNotificaciones, markNotificacionRead, type Notificacion } from '@/services/seguimiento';

export default function NotificacionesScreen() {
  const [items, setItems] = useState<Notificacion[]>([]);
  const [total, setTotal] = useState(0);
  const [onlyUnread, setOnlyUnread] = useState(false);
  const [more, setMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [marking, setMarking] = useState<string | null>(null);
  const [error, setError] = useState('');

  const load = useCallback(async (offset = 0) => {
    setLoading(true);
    setError('');
    try {
      const auth = await resolveMobileReportAuth();
      if (!auth) throw new Error('Inicia sesión para consultar tus notificaciones.');
      const result = await listNotificaciones(auth, offset, onlyUnread);
      setItems((previous) => offset ? [...previous, ...result.items] : result.items);
      setMore(result.hay_mas);
      setTotal(result.total_no_leidas);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos cargar tus notificaciones.');
    } finally {
      setLoading(false);
    }
  }, [onlyUnread]);

  useFocusEffect(useCallback(() => {
    void load();
  }, [load]));

  async function read(item: Notificacion) {
    if (marking || item.leida_en) return;
    setMarking(item.id);
    setError('');
    try {
      const auth = await resolveMobileReportAuth();
      if (!auth) throw new Error('Inicia sesión nuevamente.');
      const saved = await markNotificacionRead(auth, item.id);
      setTotal((count) => Math.max(0, count - 1));
      setItems((previous) => onlyUnread
        ? previous.filter((entry) => entry.id !== item.id)
        : previous.map((entry) => entry.id === item.id ? saved : entry));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos marcar la notificación como leída.');
    } finally {
      setMarking(null);
    }
  }

  return (
    <SafeAreaView style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.row}>
          <Text accessibilityRole="header" style={styles.title}>Notificaciones</Text>
          <Link href="/ingresar" asChild>
            <Pressable accessibilityRole="link" style={styles.action}><Text style={styles.actionText}>Mi sesión</Text></Pressable>
          </Link>
        </View>
        <Text accessibilityLiveRegion="polite" style={styles.text}>{total} sin leer</Text>
        <View style={styles.actions}>
          <Pressable accessibilityRole="button" accessibilityState={{ selected: onlyUnread, disabled: loading || !!marking }}
            disabled={loading || !!marking} onPress={() => { setItems([]); setOnlyUnread((value) => !value); }} style={styles.action}>
            <Text style={styles.actionText}>{onlyUnread ? 'Ver todas' : 'Ver sin leer'}</Text>
          </Pressable>
          <Pressable accessibilityRole="button" disabled={loading || !!marking} onPress={() => void load()} style={styles.action}>
            <Text style={styles.actionText}>Actualizar</Text>
          </Pressable>
        </View>
        {!!error && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}
        {loading && <ActivityIndicator accessibilityLabel="Cargando notificaciones" color="#17634e" />}
        {!loading && !error && items.length === 0 && <Text style={styles.text}>{onlyUnread ? 'No tienes notificaciones sin leer.' : 'No tienes notificaciones.'}</Text>}
        {items.map((item) => (
          <View key={item.id} style={styles.card}>
            <View style={styles.row}>
              <Text style={styles.badge}>{item.leida_en ? 'Leída' : 'Sin leer'}</Text>
              <Text style={styles.muted}>{new Date(item.creada_en).toLocaleString('es-CO')}</Text>
            </View>
            <Text style={styles.text}>{item.mensaje}</Text>
            <View style={styles.actions}>
              {!!item.reporte_id && <Link href={{ pathname: '/reportes', params: { reporteId: item.reporte_id } }} asChild>
                <Pressable accessibilityRole="link" style={styles.action}><Text style={styles.actionText}>Ver reporte</Text></Pressable>
              </Link>}
              {!!item.orden_id && <Link href="/ordenes" asChild>
                <Pressable accessibilityRole="link" style={styles.action}><Text style={styles.actionText}>Ver órdenes</Text></Pressable>
              </Link>}
              {!item.leida_en && <Pressable accessibilityRole="button" disabled={!!marking || loading}
                accessibilityState={{ busy: marking === item.id, disabled: !!marking || loading }}
                accessibilityLabel={`Marcar como leída: ${item.mensaje}`} style={styles.action} onPress={() => void read(item)}>
                <Text style={styles.actionText}>{marking === item.id ? 'Guardando…' : 'Marcar como leída'}</Text>
              </Pressable>}
            </View>
          </View>
        ))}
        {more && !loading && <Pressable accessibilityRole="button" disabled={!!marking} style={styles.action}
          onPress={() => void load(items.length)}><Text style={styles.actionText}>Cargar más</Text></Pressable>}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#f3f7f3' },
  content: { padding: 20, gap: 14 },
  title: { fontSize: 27, fontWeight: '700', color: '#173d35' },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  action: { minHeight: 44, paddingHorizontal: 12, justifyContent: 'center', alignSelf: 'flex-start', borderRadius: 8, backgroundColor: '#e4efe7' },
  actionText: { color: '#173d35', fontWeight: '600' },
  card: { borderRadius: 14, padding: 14, gap: 10, borderWidth: 1, borderColor: '#cddbd0', backgroundColor: '#fff' },
  badge: { color: '#173d35', fontWeight: '700' },
  text: { fontSize: 16, color: '#173d35' },
  muted: { color: '#496058' },
  error: { color: '#8b2626' },
});
