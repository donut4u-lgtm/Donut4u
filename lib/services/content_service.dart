import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import '../models/post.dart';
import '../models/topic.dart';

/// Gets the content that the internet crawler collected.
/// The crawler searches the internet all day and puts every post in ONE
/// column only, so columns never repeat each other.
class ContentService {
  static final ContentService _instance = ContentService._internal();
  factory ContentService() => _instance;
  ContentService._internal();

  static const String _url =
      'https://raw.githubusercontent.com/donut4u-lgtm/Donut4u/data/posts.json';

  Map<String, List<Post>> _byTopic = {};
  DateTime? _fetchedAt;
  Future<void>? _inFlight;

  /// Forget the saved copy so the next call downloads again.
  void invalidate() {
    _fetchedAt = null;
  }

  Future<List<Post>> postsForTopic(Topic topic) async {
    await _ensure();
    return _byTopic[topic.id] ?? <Post>[];
  }

  Future<void> _ensure() {
    final last = _fetchedAt;
    if (last != null && DateTime.now().difference(last) < const Duration(seconds: 50)) {
      return Future.value();
    }
    _inFlight ??= _download().whenComplete(() => _inFlight = null);
    return _inFlight!;
  }

  Future<void> _download() async {
    try {
      final minute = DateTime.now().millisecondsSinceEpoch ~/ 60000;
      final res = await http
          .get(Uri.parse('$_url?t=$minute'), headers: const {'Cache-Control': 'no-cache'})
          .timeout(const Duration(seconds: 25));
      if (res.statusCode != 200) {
        debugPrint('posts.json HTTP ${res.statusCode}');
        return;
      }
      final data = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
      final list = (data['posts'] as List?) ?? const [];
      final map = <String, List<Post>>{};
      for (final raw in list) {
        try {
          final m = raw as Map<String, dynamic>;
          final id = (m['topicId'] ?? '').toString();
          if (id.isEmpty) continue;
          map.putIfAbsent(id, () => []).add(_toPost(m));
        } catch (_) {}
      }
      for (final l in map.values) {
        l.sort((a, b) => b.createdAt.compareTo(a.createdAt));
      }
      if (map.isNotEmpty) {
        _byTopic = map;
        _fetchedAt = DateTime.now();
      }
    } catch (e) {
      debugPrint('Download error: $e');
    }
  }

  Post _toPost(Map<String, dynamic> m) {
    final kind = (m['kind'] ?? 'article').toString();
    final isVideo = kind == 'video' || kind == 'short';
    final videoId = (m['videoId'] ?? '').toString();
    final videoUrl = (m['videoUrl'] ?? '').toString();
    var link = (m['url'] ?? '').toString();
    if (isVideo) {
      if (videoId.isNotEmpty) {
        link = 'https://www.youtube.com/watch?v=$videoId';
      } else if (videoUrl.isNotEmpty) {
        link = videoUrl;
      }
    }
    final topic = (m['topic'] ?? '').toString();
    return Post(
      id: (m['id'] ?? link).toString(),
      topic: topic,
      title: (m['title'] ?? '').toString(),
      body: (m['body'] ?? '').toString(),
      type: isVideo ? PostType.video : PostType.image,
      mediaUrl: (m['image'] ?? '').toString(),
      authorId: 'donut4u',
      authorName: topic,
      createdAt: DateTime.tryParse((m['published'] ?? '').toString())?.toLocal() ??
          DateTime.now(),
      isFresh: true,
      isUserPost: false,
      sourceName: (m['source'] ?? '').toString(),
      sourceUrl: link,
    );
  }
}
