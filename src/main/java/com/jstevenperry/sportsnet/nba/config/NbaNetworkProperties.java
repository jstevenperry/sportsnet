package com.jstevenperry.sportsnet.nba.config;

import com.jstevenperry.sportsnet.framework.util.AbstractNetworkProperties;
import com.jstevenperry.sportsnet.framework.util.AbstractNetworkUtils;
import org.apache.commons.lang3.StringUtils;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NbaNetworkProperties extends AbstractNetworkProperties {
    private final SportsnetProperties sportsnetProperties;

    @Override
    public String getSport() {
        return StringUtils.remove(sportsnetProperties.getSportsnetNbaUri(), '/');
    }

    public NbaNetworkProperties(final AbstractNetworkUtils networkUtils,
                                final SportsnetProperties sportsnetProperties) {
        super(networkUtils, sportsnetProperties);
        this.sportsnetProperties = sportsnetProperties;
    }
}
