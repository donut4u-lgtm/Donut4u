import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:firebase_core/firebase_core.dart';

import 'services/feed_service.dart';
import 'services/auth_service.dart';
import 'services/data_service.dart';
import 'services/notification_service.dart';
import 'screens/home_screen.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // Firebase is optional. The app must still start without it.
  try {
    await Firebase.initializeApp();
  } catch (e) {
    debugPrint('Firebase unavailable; starting in local mode: $e');
  }

  final auth = AuthService();
  await auth.initialize();
  await DataService().initialize();

  // Display the app before attempting optional push notifications.
  runApp(Donut4uApp(auth: auth));

  // Do not construct NotificationService when Firebase is unavailable.
  if (Firebase.apps.isNotEmpty) {
    try {
      await NotificationService().initialize();
    } catch (e) {
      debugPrint('Push notifications unavailable: $e');
    }
  }
}

class Donut4uApp extends StatelessWidget {
  final AuthService auth;

  const Donut4uApp({super.key, required this.auth});

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider.value(value: auth),
        ChangeNotifierProvider(
          create: (_) => FeedService()..initialize(),
        ),
      ],
      child: MaterialApp(
        title: 'Donut4U Magazine',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          colorScheme: ColorScheme.fromSeed(
            seedColor: const Color(0xFFFF6B6B),
            brightness: Brightness.light,
          ),
          useMaterial3: true,
        ),
        home: const HomeScreen(),
      ),
    );
  }
}
