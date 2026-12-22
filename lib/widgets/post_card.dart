import 'dart:convert';
import 'dart:typed_data';
import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import '../models/post.dart';
import '../screens/article_screen.dart';
import '../screens/profile_screen.dart';
import 'comment_count.dart';
import 'like_button.dart';

// Photos posted by users are saved inside the post (data:image/...;base64,...).
// Decode each one only once.
final Map<String, Uint8List> _photoCache = {};

Uint8List? _photoBytes(String url) {
  final cached = _photoCache[url];
  if (cached != null) return cached;
  try {
    final bytes = base64Decode(url.substring(url.indexOf(',') + 1));
    if (_photoCache.length > 40) _photoCache.clear();
    _photoCache[url] = bytes;
    return bytes;
  } catch (_) {
    return null;
  }
}

const double _imageHeight = 190;

class PostCard extends StatelessWidget {
  final Post post;
  final VoidCallback? onTapStoryOrVideo;

  const PostCard({
    super.key,
    required this.post,
    this.onTapStoryOrVideo,
  });

  void _openArticle(BuildContext context) {
    Navigator.push(
      context,
      MaterialPageRoute(builder: (_) => ArticleScreen(post: post)),
    );
  }

  void _openProfile(BuildContext context) {
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => ProfileScreen(userId: post.authorId, name: post.authorName),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final isMedia = post.type == PostType.story || post.type == PostType.video;
    final hasImage = post.type == PostType.image &&
        post.mediaUrl != null &&
        (post.mediaUrl!.startsWith('http') || post.mediaUrl!.startsWith('data:image'));
    final hasSource = post.sourceUrl != null && post.sourceUrl!.isNotEmpty;

    VoidCallback? onTap;
    if (isMedia) {
      onTap = onTapStoryOrVideo;
    } else if (hasSource) {
      onTap = () => _openArticle(context);
    }

    // Only people have profiles, not news sources. Inside a profile page
    // we don't open the same profile again.
    final canOpenProfile = post.isUserPost &&
        post.authorId.isNotEmpty &&
        context.findAncestorWidgetOfExactType<ProfileScreen>() == null;

    final topicColor = _colorForTopic(post.topic);
    // News shows the real publisher (for example "Inquirer"). Posts written
    // by people show the person's name.
    final shownName = (!post.isUserPost &&
            post.sourceName != null &&
            post.sourceName!.isNotEmpty)
        ? post.sourceName!
        : post.authorName;

    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      elevation: 1,
      color: Colors.white,
      surfaceTintColor: Colors.transparent,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      child: Container(
        decoration: BoxDecoration(
          border: Border(left: BorderSide(color: topicColor, width: 4)),
        ),
        child: InkWell(
          onTap: onTap,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Picture first, like a magazine.
              if (hasImage)
                post.mediaUrl!.startsWith('data:image')
                    ? _memoryPhoto(post.mediaUrl!)
                    : CachedNetworkImage(
                        imageUrl: post.mediaUrl!,
                        width: double.infinity,
                        height: _imageHeight,
                        fit: BoxFit.cover,
                        placeholder: (context, url) => Container(
                          height: _imageHeight,
                          color: Colors.grey.shade200,
                        ),
                        errorWidget: (context, url, error) => const SizedBox.shrink(),
                      ),
              if (isMedia)
                SizedBox(
                  height: _imageHeight,
                  width: double.infinity,
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      Container(color: Colors.black87),
                      if (post.mediaUrl != null && post.mediaUrl!.startsWith('http'))
                        CachedNetworkImage(
                          imageUrl: post.mediaUrl!,
                          fit: BoxFit.cover,
                          errorWidget: (context, url, error) => const SizedBox.shrink(),
                        ),
                      Container(color: Colors.black26),
                      Center(
                        child: Icon(
                          Icons.play_circle_fill,
                          size: 60,
                          color: Colors.white.withOpacity(0.95),
                        ),
                      ),
                      Positioned(
                        left: 10,
                        top: 10,
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: post.type == PostType.story
                                ? Colors.purple.shade100
                                : Colors.blue.shade100,
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: Text(
                            post.type == PostType.story ? 'STORY' : 'VIDEO',
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.bold,
                              color: post.type == PostType.story
                                  ? Colors.purple.shade800
                                  : Colors.blue.shade800,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              Padding(
                padding: const EdgeInsets.fromLTRB(14, 12, 14, 8),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        // Tap the picture or name of a person to see the profile.
                        Expanded(
                          child: InkWell(
                            onTap: canOpenProfile ? () => _openProfile(context) : null,
                            borderRadius: BorderRadius.circular(20),
                            child: Padding(
                              padding: const EdgeInsets.symmetric(vertical: 4),
                              child: Row(
                                children: [
                                  CircleAvatar(
                                    radius: 14,
                                    backgroundColor: topicColor,
                                    child: Text(
                                      shownName.isNotEmpty ? shownName[0].toUpperCase() : '?',
                                      style: const TextStyle(
                                        color: Colors.white,
                                        fontWeight: FontWeight.bold,
                                        fontSize: 12,
                                      ),
                                    ),
                                  ),
                                  const SizedBox(width: 8),
                                  Expanded(
                                    child: Text(
                                      shownName,
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        _topicChip(topicColor),
                        const SizedBox(width: 8),
                        Text(
                          _timeAgo(post.createdAt),
                          style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      post.title,
                      style: const TextStyle(
                        fontWeight: FontWeight.w800,
                        fontSize: 17,
                        height: 1.25,
                      ),
                    ),
                    if (post.body.isNotEmpty) ...[
                      const SizedBox(height: 6),
                      Text(
                        post.body,
                        maxLines: 3,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 14, color: Colors.grey.shade800, height: 1.35),
                      ),
                    ],
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        LikeButton(post: post),
                        const SizedBox(width: 16),
                        CommentCount(post: post),
                        const Spacer(),
                        if (post.isUserPost)
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                            decoration: BoxDecoration(
                              color: Colors.blue.shade50,
                              borderRadius: BorderRadius.circular(4),
                            ),
                            child: Text(
                              'USER',
                              style: TextStyle(
                                fontSize: 10,
                                color: Colors.blue.shade700,
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                          )
                        else if (hasSource && !isMedia)
                          TextButton.icon(
                            style: TextButton.styleFrom(
                              padding: const EdgeInsets.symmetric(horizontal: 6),
                              minimumSize: const Size(0, 32),
                              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                            ),
                            onPressed: () => _openArticle(context),
                            icon: const Icon(Icons.article_outlined, size: 16),
                            label: const Text('Basahin'),
                          ),
                      ],
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _topicChip(Color color) {
    final text = Color.alphaBlend(Colors.black.withOpacity(0.25), color);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: color.withOpacity(0.14),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        post.topic,
        style: TextStyle(fontSize: 10.5, fontWeight: FontWeight.w700, color: text),
      ),
    );
  }

  Widget _memoryPhoto(String url) {
    final bytes = _photoBytes(url);
    if (bytes == null) return const SizedBox.shrink();
    return Image.memory(
      bytes,
      width: double.infinity,
      height: _imageHeight,
      fit: BoxFit.cover,
      gaplessPlayback: true,
    );
  }

  Color _colorForTopic(String topic) {
    const colors = {
      'Viral': Colors.red,
      'Haha': Colors.orange,
      'Bago': Colors.teal,
      'Uso': Colors.indigo,
      'Balita': Colors.blueGrey,
      'Chika': Colors.purple,
      'Pagkain': Colors.deepOrange,
      'Libangan': Colors.pink,
      'Sports': Colors.green,
      'Tekno': Colors.cyan,
      'Pag-ibig': Colors.redAccent,
      'Lokal': Colors.brown,
    };
    return colors[topic] ?? Colors.grey;
  }

  String _timeAgo(DateTime dt) {
    final diff = DateTime.now().difference(dt);
    if (diff.inSeconds < 60) return '${diff.inSeconds}s';
    if (diff.inMinutes < 60) return '${diff.inMinutes}m';
    if (diff.inHours < 48) return '${diff.inHours}h';
    return '${diff.inDays}d';
  }
}
