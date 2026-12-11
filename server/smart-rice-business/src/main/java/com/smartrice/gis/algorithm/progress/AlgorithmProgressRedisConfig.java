package com.smartrice.gis.algorithm.progress;

import com.smartrice.gis.constants.RedisKeys;
import jakarta.annotation.Resource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.listener.ChannelTopic;
import org.springframework.data.redis.listener.RedisMessageListenerContainer;

/**
 * 订阅 {@link RedisKeys#ALGORITHM_PROGRESS_CHANNEL}，将 Python 进度事件交给
 * {@link AlgorithmProgressRedisSubscriber}。
 */
@Configuration
public class AlgorithmProgressRedisConfig {

    @Resource
    private AlgorithmProgressRedisSubscriber algorithmProgressRedisSubscriber;

    @Bean
    public RedisMessageListenerContainer algorithmProgressListenerContainer(
            RedisConnectionFactory connectionFactory) {
        RedisMessageListenerContainer container = new RedisMessageListenerContainer();
        container.setConnectionFactory(connectionFactory);
        container.addMessageListener(
                algorithmProgressRedisSubscriber,
                new ChannelTopic(RedisKeys.ALGORITHM_PROGRESS_CHANNEL));
        return container;
    }
}
